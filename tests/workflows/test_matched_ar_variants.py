"""Exercise the sealed plan, owner authorization and preserved failure paths."""

from contextlib import redirect_stdout
from dataclasses import replace
import hashlib
from io import StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from lane_residuals.cli import matched_ar_variants as cli
from lane_residuals.io import a2_model_roster as roster_io, development_experiment as original
from lane_residuals.modeling.matched_one_state_ar import fit_one_state_ar
from lane_residuals.workflows import matched_ar_variants as workflow
from tests.io.parameter_selection_fixture import pack
from tests.modeling.test_matched_one_state_ar import base, block


class MatchedARVariantWorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        project = self.root / "project"
        (project / "data/catalog/private").mkdir(parents=True)
        subprocess.run(["git", "init", "--quiet", str(project)], check=True)
        (project / ".gitignore").write_text("outputs/\n")
        previous = self.root / "flow_experiment"
        previous.mkdir()
        result = self.root / "flow.zip"
        result.write_bytes(b"synthetic accepted flow archive stand-in")
        self.request = workflow.Request(
            project=project, source=project, output=self.root / "qualification",
            flow_experiment=previous, flow_result=result, flow_experiment_sha256="b" * 64,
            flow_result_sha256=original.sha(result), expected_tree="synthetic", expected_runtime="synthetic",
        )
        self.ids = [f"development_{n}" for n in range(7)]
        blocks = [block(name, rows=40) for name in self.ids]
        for item in blocks:
            item.archive.summary_sha256 = hashlib.sha256(item.outing_id.encode()).hexdigest()
        self.folds = [{"fold_id": "hold_out_" + held, "validation_outing": held,
                       "training_outings": [item for item in self.ids if item != held]} for held in self.ids]
        self.roles = [{"outing_id": name, "cohort_role": "development"} for name in self.ids]
        self.roles.extend({"outing_id": name, "cohort_role": "final_test"} for name in ("scored_a", "scored_b"))
        frozen_inputs = SimpleNamespace(
            blocks=blocks, context=SimpleNamespace(cohort={"outings": self.roles}),
        )
        native = SimpleNamespace(
            one_state_inputs=SimpleNamespace(temporal_inputs=SimpleNamespace(previous_inputs=frozen_inputs)),
            unchanged=lambda: None,
        )
        marker = {"folds": self.folds, "original_gaussian_experiment_sha256": "c" * 64}
        self.original_marker = {"folds": self.folds, "original_cohort_sha256": "d" * 64, "row_manifest_sha256": "e" * 64}
        transform = base(240)
        accepted, _ = fit_one_state_ar(transform, blocks[1:])
        family = SimpleNamespace(temporal=SimpleNamespace(gaussian=transform, one_state=accepted),
                                 hashes={"conditional_gaussian": "f" * 64})
        patches = (
            patch.object(workflow, "load_families", return_value=(
                native, marker, self.original_marker, {fold["fold_id"]: family for fold in self.folds},
            )),
            patch.object(workflow, "source_guard", return_value={"consumer_git_tree": "synthetic"}),
        )
        for active in patches:
            active.start()
            self.addCleanup(active.stop)

    def seal(self):
        plan = workflow.prepare(self.request)
        return plan, original.sha(self.request.output / workflow.PLAN)

    def test_plan_retains_every_original_fold_and_prepare_performs_no_fit(self):
        with patch.object(workflow, "_fit_restarts") as fit:
            plan, _ = self.seal()
        fit.assert_not_called()
        self.assertEqual([item["fold"] for item in plan["folds"]], self.folds)
        self.assertEqual(plan["excluded_original_final_outings"], ["scored_a", "scored_b"])
        self.assertEqual({row["training"]["frames"] for row in plan["folds"]}, {240})
        self.assertFalse(plan["new_real_fit_authorized"])
        self.assertEqual(plan["owner_statement"], workflow.OWNER_STATEMENT)
        self.assertEqual(plan["protocol"]["planner_admission_rule"], workflow.ADMISSION_RULE)
        self.assertEqual({s.name for s in self.request.output.iterdir()}, {workflow.PLAN})

    def test_review_displays_the_exact_statement_rule_and_digest_and_refuses_a_repin(self):
        plan, pin = self.seal()
        args = ["review", "--output", str(self.request.output)]
        with redirect_stdout(StringIO()) as terminal:
            self.assertEqual(cli.main(args), 0)
        for expected in (plan["owner_statement"], plan["protocol"]["planner_admission_rule"], pin):
            self.assertIn(expected, terminal.getvalue())
        self.assertEqual(original.sha(self.request.output / workflow.PLAN), pin)

        plan["owner_statement"] = "A substituted statement"
        path = self.request.output / workflow.PLAN
        path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError, "current_approval_plan_required"):
            cli.main(args)
        with self.assertRaisesRegex(ValueError, "approved_plan_changed"):
            workflow.train(self.request, original.sha(path))
        self.assertFalse((self.request.output / workflow.CLAIM).exists())

    def test_consumed_outing_in_training_or_stale_approval_are_rejected(self):
        self.folds[0]["training_outings"][-1] = "scored_a"
        with patch.object(workflow, "_fit_restarts") as fit:
            with self.assertRaisesRegex(ValueError, "exact_training_outings"):
                self.seal()
            self.assertFalse(self.request.output.exists())
            self.folds[0]["training_outings"][-1] = self.ids[-1]
            self.seal()
            with self.assertRaisesRegex(ValueError, "digest_mismatch"):
                workflow.train(self.request, "0" * 64)
        fit.assert_not_called()
        self.assertFalse((self.request.output / workflow.CLAIM).exists())

    def test_scope_and_ledger_bind_to_the_approved_plan_even_on_renamed_output(self):
        plan, pin = self.seal()
        def qualification(fold, variant, _index, directory):
            authorization = json.loads((self.request.output / workflow.AUTHORIZATION).read_text())
            self.assertEqual(authorization["approved_plan_sha256"], pin)
            self.assertEqual(authorization["owner_statement"], plan["owner_statement"])
            self.assertEqual(authorization["approval_revision"], plan["approval_revision"])
            self.assertEqual(sorted(set(fold.training.drive_ids)), fold.identity["fold"]["training_outings"])
            row = {"status": "qualified", "variant": variant,
                   "fold_id": fold.identity["fold"]["fold_id"], "failed_restarts": 0}
            workflow.write(directory / "qualification.private.json", row)
            return row

        with patch.object(workflow, "_qualify", side_effect=qualification) as fit:
            report = workflow.train(self.request, pin)
            self.assertEqual(fit.call_count, 14)
        self.assertEqual(report["qualified_folds"], {name: 7 for name in workflow.CONFIGS})
        self.assertEqual({row["status"] for row in report["planner_admission"].values()}, {"eligible"})
        self.assertFalse(report["final_evaluation_performed"])
        with ZipFile(self.request.result_zip) as bundle:
            self.assertIsNone(bundle.testzip())
        with self.assertRaisesRegex(ValueError, "preserve_result_zip"):
            workflow.train(self.request, pin)

        another = replace(self.request, output=self.root / "different_run")
        self.assertEqual(workflow.prepare(another), plan)
        with patch.object(workflow, "_qualify") as fit:
            with self.assertRaisesRegex(ValueError, "design_already_attempted"):
                workflow.train(another, original.sha(another.output / workflow.PLAN))
        fit.assert_not_called()

    def test_planner_admission_requires_all_folds_and_zero_failed_starts(self):
        _, pin = self.seal()

        def qualification(fold, variant, index, directory):
            row = {"status": "qualified", "variant": variant,
                   "fold_id": fold.identity["fold"]["fold_id"], "failed_restarts": 0}
            if variant == "frozen_cap_ar" and index == 1:
                row["failed_restarts"] = 1
            if variant == "two_state_aiohmm" and index == 2:
                row["status"] = "fit_failed"
                row.pop("failed_restarts")
            workflow.write(directory / "qualification.private.json", row)
            return row

        with patch.object(workflow, "_qualify", side_effect=qualification):
            report = workflow.train(self.request, pin)
        frozen, switching = (report["planner_admission"][variant] for variant in workflow.CONFIGS)
        self.assertEqual((frozen["status"], frozen["qualified_folds"], frozen["reported_failed_restarts"]),
                         ("ineligible", 7, 1))
        self.assertEqual(frozen["reasons"], ["failed_restarts"])
        self.assertEqual((switching["status"], switching["qualified_folds"]), ("ineligible", 6))
        self.assertEqual(switching["folds_without_restart_table"], [self.folds[2]["fold_id"]])
        self.assertEqual(switching["reasons"], ["incomplete_fold_qualification", "restart_table_unavailable"])

    def test_interruption_preserves_progress_and_refuses_another_attempt(self):
        _, pin = self.seal()
        first = {"status": "qualified", "variant": "frozen_cap_ar", "fold_id": self.folds[0]["fold_id"],
                 "failed_restarts": 0}
        with patch.object(workflow, "_qualify", side_effect=[first, KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                workflow.train(self.request, pin)
        failure = json.loads((self.request.output / workflow.AFTER_CLAIM_FAILURE).read_text())
        self.assertEqual(failure["approved_plan_sha256"], pin)
        self.assertEqual(failure["error_type"], "KeyboardInterrupt")
        self.assertEqual(failure["active_fit"], {"fold_id": first["fold_id"], "variant": "two_state_aiohmm"})
        self.assertEqual(failure["completed_fold_results"], [first])
        self.assertFalse(self.request.result_zip.exists())
        another = replace(self.request, output=self.root / "after_interrupt")
        workflow.prepare(another)
        with patch.object(workflow, "_qualify") as fit:
            with self.assertRaisesRegex(ValueError, "design_already_attempted"):
                workflow.train(another, original.sha(another.output / workflow.PLAN))
        fit.assert_not_called()

    def test_fit_failure_is_written_as_evidence(self):
        _, folds, _, _ = workflow._prepare(self.request)
        directory = self.root / "failed_arm"
        directory.mkdir()
        with patch.object(workflow, "_fit_restarts", side_effect=ValueError("all synthetic restarts failed")):
            report = workflow._qualify(folds[0], "two_state_aiohmm", 0, directory)
        self.assertEqual(report["status"], "fit_failed")
        self.assertEqual(json.loads((directory / "qualification.private.json").read_text()), report)

    def test_roster_loads_completed_archive_with_missing_failed_fit_artifacts(self):
        runtime = {"python": "3.12.3"}
        source = {"consumer_git_tree": roster_io.QUALIFICATION_TREE,
                  "consumer_runtime_source_sha256": roster_io.QUALIFICATION_RUNTIME,
                  "consumer_runtime_versions": runtime}
        fit_restarts, write_receipt = workflow._fit_restarts, workflow.write
        sampler_failure_fold = self.folds[1]["fold_id"]

        def fit(training, *, base_config, fold_id, **kwargs):
            if base_config.state_count == 2 and fold_id != sampler_failure_fold:
                raise ValueError("synthetic fit failure")
            return fit_restarts(training, base_config=base_config, fold_id=fold_id, **kwargs)

        def write(path, value):
            if path.name == "model.private.json" and path.parent.name == "two_state_aiohmm":
                raise ValueError("synthetic sampler failure before model serialization")
            write_receipt(path, value)

        with patch.object(workflow, "source_guard", return_value=source), \
                patch.object(workflow, "_fit_restarts", side_effect=fit), \
                patch.object(workflow, "write", side_effect=write):
            plan, pin = self.seal()
            report = workflow.train(self.request, pin)

        first = plan["folds"][0]
        accepted = SimpleNamespace(
            layout={"fold": first["fold"], "saved_model_sha256": first["accepted_models_sha256"],
                    "training_pool_rows": first["training"]["frames"]},
            flow_experiment_sha256=self.request.flow_experiment_sha256,
            flow_result_sha256=self.request.flow_result_sha256,
        )
        args = (self.original_marker, plan["original_experiment_sha256"], accepted, runtime)
        bundle = self.request.result_zip
        loaded = roster_io.load_qualified_variant(bundle, original.sha(bundle), *args)
        self.assertEqual(loaded.admission, report["planner_admission"])
        self.assertEqual(loaded.state.variant, "frozen_cap_ar")
        self.assertEqual(loaded.plan_sha256, pin)
        self.assertEqual(loaded.admission["two_state_aiohmm"]["folds_without_restart_table"],
                         [fold["fold_id"] for fold in self.folds if fold["fold_id"] != sampler_failure_fold])
        prefix = "matched_ar_variants/"
        failed_fit = prefix + first["fold"]["fold_id"] + "/two_state_aiohmm/"
        failed_sampler = prefix + sampler_failure_fold + "/two_state_aiohmm/"
        frozen = prefix + first["fold"]["fold_id"] + "/frozen_cap_ar/"
        with ZipFile(bundle) as archive:
            members = {name: archive.read(name) for name in archive.namelist() if name != "SHA256SUMS"}
        fit_receipt = json.loads(members[failed_fit + "qualification.private.json"])
        sampler_receipt = json.loads(members[failed_sampler + "qualification.private.json"])
        self.assertEqual(fit_receipt["status"], "fit_failed")
        self.assertNotIn(failed_fit + "fit.private.json", members)
        self.assertEqual(sampler_receipt["status"], "sampler_failed")
        self.assertIn(failed_sampler + "fit.private.json", members)
        self.assertNotIn(failed_sampler + "model.private.json", members)
        self.assertEqual(loaded.model_sha256, hashlib.sha256(members[frozen + "model.private.json"]).hexdigest())

        for name, changes, message in (
            ("missing_model", {frozen + "model.private.json": None}, "model_roster_qualification_fold_hashes"),
            ("unexpected_fit", {failed_fit + "fit.private.json": b"{}"}, "model_roster_qualification_member_census"),
        ):
            with self.subTest(name=name):
                modified = {**members, **changes}
                archive = self.root / (name + ".zip")
                archive.write_bytes(pack({key: value for key, value in modified.items() if value is not None}))
                with self.assertRaisesRegex(ValueError, message):
                    roster_io.load_qualified_variant(archive, original.sha(archive), *args)

    def test_native_fits_publish_restarts_and_roundtrip_probes_for_both_variants(self):
        _, folds, _, _ = workflow._prepare(self.request)
        for variant in workflow.CONFIGS:
            with self.subTest(variant=variant):
                directory = self.root / variant
                directory.mkdir()
                row = workflow._qualify(folds[0], variant, 0, directory)
                self.assertIn(row["status"], {"qualified", "fit_not_converged"}, row)
                self.assertEqual(row["validation_draw_shape"], [workflow.SAMPLE_COUNT, 40, 21])
                self.assertEqual(row["model_sha256"], original.sha(directory / "model.private.json"))
                report = json.loads((directory / "fit.private.json").read_text())
                self.assertEqual(report["selected"]["validation_sequence_count"], 0)
                self.assertEqual(len(report["restarts"]), 3)
                self.assertEqual(sum(r["selected"] for r in report["restarts"]), 1)
                self.assertEqual(row["selected_em_iterations"], report["selected"]["metrics"]["em_iteration_count"])
                self.assertEqual(row["selected_first_fit_warning"], next(iter(report["selected"]["warnings"]), None))
                if variant == "frozen_cap_ar":
                    self.assertTrue(row["one_state_coefficient_parity"]["passed"])
                    self.assertEqual(len({r["training_joint_log_probability_standardized"]
                                          for r in report["restarts"]}), 1)
