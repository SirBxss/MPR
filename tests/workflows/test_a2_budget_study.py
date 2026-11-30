"""Exercise the rate selector and the calibration-to-audit evidence boundary."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_budget_pilot as pilot, a2_budget_study as study, a2_replay_exposure as exposure
from lane_residuals.domain import a2_repeated_budget as support, planner_parameter_selection as a2
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.io import a2_budget_pilot as reader, development_experiment as original
from lane_residuals.workflows import a2_budget_pilot as prior, a2_budget_study as workflow
from lane_residuals.workflows import a2_replay_exposure as exposure_workflow
from lane_residuals.workflows.locked_development_export import write
from tests.workflows.test_a2_budget_pilot import PilotFixture


def synthetic_exposure(root: Path):
    """Prepare a small synthetic receipt without depending on the old nominal replay workflow."""
    project = root / "project"
    project.mkdir()
    fixture = PilotFixture(project)
    args = fixture.arguments(root / "study")
    inputs = reader.load_pinned_inputs(project, fixture.experiment, args["experiment_sha256"], args["archive_set_sha256"])
    source = {
        "consumer_git_tree": workflow.PR64_TREE, "consumer_runtime_source_sha256": workflow.PR64_RUNTIME,
        "consumer_runtime_versions": {"synthetic": "fixture"},
    }
    specs = (*inputs.calibration, inputs.audit_outing)
    eligible = {spec.outing_id: prior._sequence_metadata(spec, reader.open_accepted_outing(spec, labels=False)[0])
                for spec in specs}
    audit_rows = [row.record() for row in pilot.spread(eligible.pop(inputs.audit), a2.CONTEXTS_PER_OUTING)]
    parent = pilot.build_panel(eligible)
    panel, findings = support.support_panel(parent, {spec.outing_id: spec.offsets for spec in inputs.calibration})
    report = {
        "revision": exposure.REVISION, "protocol": exposure.PROTOCOL,
        "source": source, "status": exposure_workflow.READY, "stop_reasons": [],
        "experiment_sha256": args["experiment_sha256"], "accepted_archive_set_sha256": args["archive_set_sha256"],
        "fixed_rate_candidate_indices": [1, 2, 6],
        "coverage": {key: findings[key] for key in (
            "parent_context_count", "common_context_count", "common_contexts_by_outing",
            "parent_frame_length_histograms_by_outing", "common_frame_length_histograms_by_outing")},
        "common_contexts": findings["common_contexts"],
        "common_panel_sha256": reader.value_sha256(
            [{"sequence": row.record(), "donor_starts": donors} for row, donors in zip(panel.contexts, panel.donors)]),
        "subset_exposure": exposure.exposure(panel, findings["subsets"]),
        "development_evaluation_target": {
            "scope": "previously_consulted_inner_development_audit", "outing_id": inputs.audit,
            "numeric_sha256": inputs.audit_outing.numeric_sha256, "archive_sha256": inputs.audit_outing.archive_sha256,
            "disjoint_from_every_calibration_subset": True, "contexts": audit_rows,
            "sequence_count": len(audit_rows), "frame_count": sum(row["frame_count"] for row in audit_rows),
            "contexts_sha256": reader.value_sha256(audit_rows),
        },
        **dict.fromkeys(("residual_arrays_decoded", "model_fit_attempted", "sampling_attempted",
                        "outer_held_numeric_opened", "inner_audit_numeric_opened",
                        "calibration_budget_selection_authorized"), False),
    }
    seal = root / "preflight"
    seal.mkdir()
    path = seal / exposure_workflow.RECEIPT
    write(path, report)
    return fixture, args | {"exposure_receipt": path, "exposure_sha256": original.sha(path)}, source, report


class BudgetStudyTests(unittest.TestCase):
    def test_sampler_trace_preserves_draws_and_checks_exact_identity_not_value(self):
        contexts = (pilot.Sequence("a", 0, 0, 3, (100_000_000,) * 2),
                    pilot.Sequence("b", 0, 0, 3, (100_000_000,) * 2))
        panel = pilot.Panel(contexts, ({"a": [(0,)]}, {"a": [(0,)]}), {})
        pool = {"a": np.zeros((3, 21))}
        mask = np.empty((2, pilot.DRAWS), dtype=bool)
        expected = pilot.empirical_profiles(panel, pool)
        actual = pilot.empirical_profiles(panel, pool, exact_replay=mask)
        np.testing.assert_array_equal(actual, expected)
        self.assertTrue(mask[0].all())
        self.assertFalse(mask[1].any())
        expected_replay = {"per_context_probability": [{"value": 1.}, {"value": 0.}],
                           "macro_probability": {"value": .5}, "certain_context_indices": [0]}
        result = study.realized_replay(mask, panel, expected_replay)
        self.assertEqual(result["exact_draws_by_context"], [pilot.DRAWS, 0])
        self.assertEqual(result["macro_probability_realized"], .5)
        with self.assertRaisesRegex(RegistryError, "budget_study_deterministic_replay_mismatch"):
            study.realized_replay(~mask, panel, expected_replay)

    def test_selection_and_audit_keep_the_rate_axis_and_default_tie_rule(self):
        context = pilot.Sequence("a", 0, 0, 4, (100_000_000,) * 3)
        panel = pilot.Panel((context,), ({},), {})
        conditions = np.full((4, 1), 25.)
        profiles = np.random.default_rng(241).normal(0., .02, size=(pilot.DRAWS, 4, 21))
        indices = [2, 5, 6]
        score = study.selection_score(profiles, panel, conditions, np.array([0, 4]), indices)
        expected = [a2.rollout_costs_for_config(profiles, conditions[:, 0], context.intervals(),
                                               study.CONFIGS[index], a2.TASKS)["loss"].mean()
                    for index in indices]
        np.testing.assert_allclose(np.asarray(score["candidate_macro_components"])[:, -1], expected)
        self.assertEqual(score["candidate"], indices[int(np.argmin(expected))])
        self.assertEqual(study._choose(np.ones(3), [1, 2, 6]), 2)
        audited = study.audit_grid(profiles[0], conditions[:, 0], [context], [6])
        direct = a2.rollout_costs_for_config(profiles[:1], conditions[:, 0], context.intervals(),
                                             study.CONFIGS[6], a2.TASKS)["loss"].mean()
        self.assertEqual(list(audited), ["6"])
        self.assertEqual(audited["6"]["observed"]["loss"], direct)

    def test_frozen_selection_is_required_and_partial_fit_keeps_paired_audit(self):
        with TemporaryDirectory() as temp:
            fixture, args, source, sealed = synthetic_exposure(Path(temp))
            audit_path = fixture.numeric_paths[fixture.outings[-1]]
            audit_blob = audit_path.read_bytes()
            audit_path.unlink()
            real_fit = prior._fit_panel
            memberships = []

            def fit(blocks, *args, **kwargs):
                memberships.append([block.outing_id for block in blocks])
                if len(memberships) == 1:
                    raise ValueError("synthetic fit failure")
                return real_fit(blocks, *args, **kwargs)

            with (patch.object(prior, "source_guard", return_value=source),
                  patch.object(prior, "_fit_panel", side_effect=fit),
                  patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened):
                with self.assertRaises(FileNotFoundError):
                    workflow.audit(**args, choices_sha256="0" * 64)
                opened.assert_not_called()
                result = workflow.select(**args)
                self.assertEqual(result["status"], workflow.FROZEN)
                self.assertEqual(memberships, [row["calibration_outing_ids"] for row in sealed["subset_exposure"]])
                self.assertEqual([r["choices"]["one_state_ar"]["status"] for r in result["subsets"]],
                                 ["fit_or_sampling_failed"] + ["selected"] * 15)
                self.assertEqual({call.args[0].outing_id for call in opened.call_args_list}, set(fixture.outings[1:-1]))
                self.assertEqual(sum(call.kwargs["labels"] for call in opened.call_args_list), 5)
                with self.assertRaises(FileExistsError):
                    workflow.select(**args)
                self.assertEqual(opened.call_count, 10)
                opened.reset_mock()
                audit_path.write_bytes(audit_blob)
                choices_sha256 = original.sha(args["output"] / workflow.CHOICES)
                with self.assertRaisesRegex(RegistryError, "experiment_input_digest_mismatch"):
                    workflow.audit(**args, choices_sha256="0" * 64)
                subset_path = args["output"] / "subsets.private/01.private.json"
                original_row = subset_path.read_bytes()
                subset_path.write_bytes(original_row + b" ")
                with self.assertRaisesRegex(RegistryError, "experiment_input_digest_mismatch"):
                    workflow.audit(**args, choices_sha256=choices_sha256)
                opened.assert_not_called()
                subset_path.write_bytes(original_row)
                report = workflow.audit(**args, choices_sha256=choices_sha256)
                self.assertEqual(report["status"], workflow.PARTIAL)
                self.assertEqual(report["failed_ar_subset_indices"], [1])
                self.assertEqual(report["by_budget"]["1"]["scored_pairs"], 4)
                self.assertEqual(report["by_budget"]["3"]["scored_pairs"], 10)
                self.assertEqual(report["by_budget"]["5"]["scored_pairs"], 1)
                self.assertEqual(report["audit_target"]["sequence_count"], 12)
                self.assertEqual([call.args[0].outing_id for call in opened.call_args_list], [fixture.outings[-1]] * 2)
                self.assertEqual([call.kwargs["labels"] for call in opened.call_args_list], [False, True])
                self.assertIsNone(report["subset_comparisons"][0]["ar_minus_equal_budget_empirical"])
                with self.assertRaises(FileExistsError):
                    workflow.audit(**args, choices_sha256=choices_sha256)
                self.assertEqual(opened.call_count, 2)

    def test_changed_panel_is_rejected_before_any_calibration_label_access(self):
        with TemporaryDirectory() as temp:
            _, args, source, sealed = synthetic_exposure(Path(temp))
            altered = args["exposure_receipt"].with_name("altered.private.json")
            write(altered, {**sealed, "common_panel_sha256": "0" * 64})
            args.update(exposure_receipt=altered, exposure_sha256=original.sha(altered))
            with (patch.object(prior, "source_guard", return_value=source),
                  patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened):
                with self.assertRaisesRegex(RegistryError, "budget_study_panel_digest"):
                    workflow.select(**args)
                self.assertEqual(opened.call_count, 5)
                self.assertTrue(all(not call.kwargs["labels"] for call in opened.call_args_list))
                self.assertFalse(args["output"].exists())
