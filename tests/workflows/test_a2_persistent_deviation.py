"""Protect the persistent-deviation decision, observed clocks and metadata boundary."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_budget_pilot as pilot, a2_budget_study as study
from lane_residuals.domain import a2_heading_sensitivity as heading, a2_persistent_deviation as deviation
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.io import a2_budget_pilot as reader, development_experiment as original
from lane_residuals.workflows import a2_budget_pilot as prior, a2_heading_sensitivity as closure
from lane_residuals.workflows import a2_persistent_deviation as workflow
from lane_residuals.workflows.locked_development_export import write
from tests.workflows.test_a2_budget_study import synthetic_exposure


class PersistentDeviationTests(unittest.TestCase):
    def test_irregular_clock_event_requires_dwell_and_same_side(self):
        periods = (100_000_000, 110_000_000, 100_000_000, 200_000_000, 110_000_000, 190_000_000)
        stop, spans = deviation._window(periods)
        self.assertEqual(stop, 7)
        self.assertEqual(spans, [(2, 5), (3, 6), (4, 7)])
        profiles = np.array([[0, 0, 3, 2, 1, 0, 0], [0, 0, -3, -2, -1, 0, 0],
                             [0, 0, 3, -2, 1, -3, 1], [0, 0, 0, 0, 4, 4, 4]], dtype=float)
        self.assertEqual(deviation.dwell_magnitude(profiles, spans).tolist(), [1., 1., 0., 4.])
        self.assertEqual(deviation._window(periods[:-1]), (0, []))

    def test_uncertainty_can_withhold_a_buffer_choice(self):
        for values, expected in (([.2, .049, .01, 0., 0.], "monte_carlo_uncertain"),
                                 ([.2, .08, .01, 0., 0.], "resolved"),
                                 ([.9, .8, .7, .6, .5], "above_grid")):
            row = deviation._risk_rows(np.array(values), .005)
            self.assertEqual(row["status"], expected)
            self.assertEqual(row["selected_buffer_m"], .03 if expected == "resolved" else None)

    def test_equal_rms_synthetic_positive_control(self):
        contexts, covariates = [], {}
        for index, speed in enumerate((12., 18., 22., 28., 32.)):
            outing = str(index)
            covariates[outing] = np.full((31, 1), speed)
            start = 0
            for sequence, length in enumerate((9, 10, 12)):
                contexts.append(pilot.Sequence(outing, sequence, start, start + length, (100_000_000,) * (length - 1)))
                start += length
        config = replace(study.CONFIGS[6], weight_heading=3200.)
        result = deviation.diagnose(pilot.Panel(tuple(contexts), (), {}), covariates, config)
        self.assertEqual(result["supported_contexts"], 15)
        self.assertEqual(result["stop_reasons"], [])
        self.assertEqual(result["contrasts"][1]["buffers_m"], [.0075, .015])
        self.assertTrue(result["contrasts"][1]["different_resolved_buffers"])

    def test_frozen_parent_and_calibration_metadata_only_stop(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            fixture, args, source, exposed = synthetic_exposure(root)
            fixture.numeric_paths[fixture.outings[-1]].unlink()
            self.assertFalse(fixture.numeric_paths[fixture.outings[0]].exists())
            heading_id = 6
            heading_weight = 3200.
            result = {
                "revision": heading.UPPER_REVISION, "protocol": heading.UPPER_PROTOCOL, "status": closure.STOPPED,
                "source": {**source, "consumer_git_tree": workflow.PR66_TREE,
                           "consumer_runtime_source_sha256": workflow.PR66_RUNTIME},
                "pr64_exposure_sha256": args["exposure_sha256"],
                "baseline_rate_candidate": exposed["fixed_rate_candidate_indices"][-1],
                "fixed_curvature_rate_weight": study.CONFIGS[6].weight_curvature_rate,
                **{key: exposed[key] for key in ("experiment_sha256", "accepted_archive_set_sha256", "common_panel_sha256")},
                "screen": {
                    "candidates": [{"candidate": heading_id, "heading_weight": heading_weight, "nominal_gate_failures": []}],
                    "feasible_candidates": [heading_id],
                    "equal_cost_heading_weight": 800.,
                    "synthetic_covariance_probes": [
                        {"choice": heading_id, "sigma_m": rms, "rho": rho}
                        for rms in deviation.SIGMAS_M for rho in deviation.RHOS
                    ],
                    "nominal_only_boundary": {"nominal_gate_failures": ["passive_probe_recovery_failed"]},
                },
                **dict.fromkeys(("residual_arrays_decoded", "model_fit_attempted", "inner_audit_numeric_opened",
                                 "outer_held_numeric_opened", "independent_outcomes_authorized"), False),
            }
            folder = root / "heading"
            folder.mkdir()
            path = folder / "result.private.json"
            write(path, result)
            args.update(heading_receipt=path, heading_sha256=original.sha(path))
            with (patch.object(prior, "source_guard", return_value=source),
                  patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened,
                  patch.object(reader, "_read_member", wraps=reader._read_member) as members):
                bad = folder / "changed.private.json"
                write(bad, {**result, "common_panel_sha256": "0" * 64})
                with self.assertRaisesRegex(RegistryError, "persistent_deviation_heading_lineage"):
                    workflow.preflight(**{**args, "heading_receipt": bad, "heading_sha256": original.sha(bad)})
                opened.assert_not_called()
                verified = workflow.preflight(**args)
                self.assertEqual(verified["status"], workflow.STOPPED)
                self.assertEqual(verified["report"]["stop_reasons"],
                                 ["support_missing_from_at_least_one_common_panel_outing"])
                self.assertEqual([call.args[0].outing_id for call in opened.call_args_list], fixture.outings[1:-1])
                self.assertTrue(all(call.kwargs == {"labels": False} for call in opened.call_args_list))
                self.assertEqual({call.args[1] for call in members.call_args_list}, set(reader.METADATA))
                with self.assertRaises(FileExistsError):
                    workflow.preflight(**args)
                self.assertEqual(opened.call_count, 5)
