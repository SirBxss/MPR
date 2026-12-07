"""Check paired forecast arithmetic, common support and outcome isolation."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_budget_pilot as pilot, a2_budget_study as study
from lane_residuals.domain import planner_parameter_selection as a2
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.io import a2_budget_pilot as reader, development_experiment as original
from lane_residuals.workflows import a2_budget_pilot as prior, a2_budget_study as repeated
from lane_residuals.workflows import a2_paired_forecast as workflow
from lane_residuals.workflows.locked_development_export import write
from tests.workflows.test_a2_budget_study import synthetic_exposure


def _fixture(root: Path):
    fixture, args, source, exposed = synthetic_exposure(root)
    predecessor = {**source, "consumer_git_tree": workflow.PR65_TREE,
                   "consumer_runtime_source_sha256": workflow.PR65_RUNTIME}
    current = {**source, "consumer_git_tree": "4" * 40, "consumer_runtime_source_sha256": "5" * 64}
    directory = args["output"]
    directory.mkdir()
    attempts = directory / "subsets.private"
    attempts.mkdir()
    inputs = reader.load_pinned_inputs(args["project"], args["experiment"], args["experiment_sha256"], args["archive_set_sha256"])
    blocks = [reader.open_accepted_outing(spec, labels=True)[0] for spec in inputs.calibration]
    _, checkpoint = prior._fit_panel(blocks, blocks[0].x[:6], np.array([0, 6]), attempts / "16_ar_state.private.json")
    plan = {
        "revision": study.REVISION, "protocol": study.PROTOCOL, "source": predecessor,
        "experiment_sha256": args["experiment_sha256"], "accepted_archive_set_sha256": args["archive_set_sha256"],
        "exposure_sha256": args["exposure_sha256"], "common_panel_sha256": exposed["common_panel_sha256"],
        "audit_contexts_sha256": exposed["development_evaluation_target"]["contexts_sha256"],
        "fixed_rate_candidate_indices": exposed["fixed_rate_candidate_indices"],
    }
    write(directory / repeated.PLAN, plan)
    rows = []
    for i, support in enumerate(exposed["subset_exposure"], start=1):
        selected = {"status": "selected", "candidate": 2, "prefix_candidate": 2, "prefix_agrees": True}
        row = {key: support[key] for key in ("budget", "calibration_frames", "calibration_sequences", "calibration_outing_ids")}
        row.update(subset_index=i, choices={"empirical": selected, "one_state_ar": {**selected, **checkpoint}})
        write(attempts / f"{i:02d}.private.json", row)
        rows.append(row)
    write(directory / repeated.CHOICES, {
        **plan, "status": repeated.FROZEN, "plan_sha256": original.sha(directory / repeated.PLAN),
        "subsets": rows, "outer_held_numeric_opened": False, "inner_audit_numeric_opened": False,
    })
    pin = original.sha(directory / repeated.CHOICES)
    with patch.object(prior, "source_guard", return_value=predecessor):
        repeated.audit(choices_sha256=pin, **args)
    return (args | {"output": root / "forecast", "study_directory": directory, "choices_sha256": pin},
            inputs, current, fixture)


class PairedForecastTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.args, self.inputs, source, self.fixture = _fixture(Path(temp.name))
        guard = patch.object(prior, "source_guard", return_value=source)
        guard.start()
        self.addCleanup(guard.stop)
        self.audit_pin = original.sha(self.args["study_directory"] / repeated.AUDIT)

    def test_forecast_uses_only_calibration_labels_and_audit_covariates(self):
        audited = self.inputs.audit_outing
        native_pin = original.pinned_json
        native_open = reader.open_accepted_outing

        def metadata(path, pin):
            self.assertNotEqual(path.name, repeated.AUDIT)
            return native_pin(path, pin)

        def open_archive(spec, *, labels):
            self.assertNotEqual(spec.outing_id, self.inputs.outer_held)
            if spec == audited:
                self.assertFalse(labels)
            return native_open(spec, labels=labels)

        with (patch.object(original, "pinned_json", side_effect=metadata),
              patch.object(reader, "open_accepted_outing", side_effect=open_archive) as opened,
              patch.object(prior, "_fit_panel", side_effect=AssertionError("unexpected refit"))):
            report = workflow.forecast(**self.args)
        self.assertEqual(report["status"], workflow.FROZEN)
        self.assertEqual(len(report["contexts"]), 12)
        self.assertEqual([call.args[0].outing_id for call in opened.call_args_list if call.kwargs["labels"]],
                         self.fixture.outings[1:-1])

        block, _ = native_open(audited, labels=True)
        pin = original.sha(self.args["output"] / workflow.FORECASTS)
        audited.archive.unlink()
        with (patch.object(reader, "open_accepted_outing", side_effect=AssertionError("scoring opened an archive")),
              patch.object(original, "pinned_json", side_effect=metadata)):
            with self.assertRaisesRegex(RegistryError, "experiment_input_digest_mismatch"):
                workflow.score(forecasts_sha256="a" * 64, prior_audit_sha256=self.audit_pin, **self.args)
        with patch.object(reader, "open_accepted_outing", side_effect=AssertionError("scoring opened an archive")):
            scored = workflow.score(forecasts_sha256=pin, prior_audit_sha256=self.audit_pin, **self.args)
            with self.assertRaises(FileExistsError):
                workflow.score(forecasts_sha256=pin, prior_audit_sha256=self.audit_pin, **self.args)
        self.assertEqual(scored["status"], workflow.COMPLETE)
        self.assertEqual(scored["matched_sequences"], 12)
        for row in scored["contexts"]:
            seq = row["sequence"]
            lo, hi = seq["start_row"], seq["stop_row"]
            direct = a2.rollout_costs_for_config(block.y[None, lo:hi], block.x[lo:hi, 0], np.array(seq["interval_ns"]) / 1e9,
                                                 study.CONFIGS[2], np.zeros((1, 3)))
            for key in a2.COMPONENTS:
                self.assertAlmostEqual(row["paired_observed"][key], float(direct[key][0, 0]), places=10)
        first = scored["contexts"][0]
        samples = np.array(report["contexts"][0]["draws"]["empirical"]["loss"])
        direct_crps = np.abs(samples - first["paired_observed"]["loss"]).mean() - np.abs(samples[:, None] - samples).mean() / 2
        self.assertAlmostEqual(first["methods"]["empirical"][str(pilot.DRAWS)]["loss"]["crps"], direct_crps)

    def test_excludes_unsupported_context_and_scores_same_count_for_both_methods(self):
        donor_windows = pilot.donor_windows

        def skip_first(target, candidates):
            return [] if target.index == 0 else donor_windows(target, candidates)

        with patch.object(pilot, "donor_windows", side_effect=skip_first):
            report = workflow.forecast(**self.args)
        self.assertEqual(len(report["contexts"]), 11)
        self.assertEqual(report["coverage"][0]["donor_windows"], 0)
        scores = workflow.score(forecasts_sha256=original.sha(self.args["output"] / workflow.FORECASTS),
                                prior_audit_sha256=self.audit_pin, **self.args)
        self.assertEqual(scores["matched_sequences"], 11)

    def test_no_donor_support_stops_before_calibration_label_access(self):
        with (patch.object(pilot, "donor_windows", return_value=[]),
              patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened):
            report = workflow.forecast(**self.args)
        self.assertEqual(report["status"], workflow.STOPPED)
        self.assertEqual(report["contexts"], [])
        self.assertTrue(all(not call.kwargs["labels"] for call in opened.call_args_list))

    def test_materially_negative_paired_cost_is_rejected(self):
        with self.assertRaisesRegex(RegistryError, "paired_forecast_negative_paired_observation"):
            workflow._paired_observation(np.array([1., 0., 0., 1.]), np.array([2., 0., 0., 2.]))
