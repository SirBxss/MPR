"""Exercise the sealed plan, owner authorization and preserved failure paths."""

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from lane_residuals.io import development_experiment as original
from lane_residuals.workflows import matched_ar_variants as workflow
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
        original_marker = {"folds": self.folds, "original_cohort_sha256": "d" * 64, "row_manifest_sha256": "e" * 64}
        family = SimpleNamespace(temporal=SimpleNamespace(gaussian=base(240)),
                                 hashes={"conditional_gaussian": "f" * 64})
        patches = (
            patch.object(workflow, "load_families", return_value=(
                native, marker, original_marker, {fold["fold_id"]: family for fold in self.folds},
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
        self.assertEqual({s.name for s in self.request.output.iterdir()}, {workflow.PLAN})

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
            self.assertTrue(authorization["original_final_outcomes_consumed_and_excluded_from_fit_configuration_and_selection"])
            self.assertEqual(sorted(set(fold.training.drive_ids)), fold.identity["fold"]["training_outings"])
            row = {"status": "qualified", "variant": variant, "fold_id": fold.identity["fold"]["fold_id"]}
            workflow.write(directory / "qualification.private.json", row)
            return row

        with patch.object(workflow, "_qualify", side_effect=qualification) as fit:
            report = workflow.train(self.request, pin)
            self.assertEqual(fit.call_count, 14)
        self.assertEqual(report["qualified_folds"], {name: 7 for name in workflow.CONFIGS})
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

    def test_fit_failure_is_written_as_evidence(self):
        _, folds, _, _ = workflow._prepare(self.request)
        directory = self.root / "failed_arm"
        directory.mkdir()
        with patch.object(workflow, "_fit_restarts", side_effect=ValueError("all synthetic restarts failed")):
            report = workflow._qualify(folds[0], "two_state_aiohmm", 0, directory)
        self.assertEqual(report["status"], "fit_failed")
        self.assertEqual(json.loads((directory / "qualification.private.json").read_text()), report)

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
