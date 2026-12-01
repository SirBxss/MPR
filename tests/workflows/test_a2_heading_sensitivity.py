"""Check the heading-only screen against the unchanged solver and input boundary."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_budget_study as study, a2_heading_sensitivity as screen
from lane_residuals.domain import planner_parameter_design as moments, planner_parameter_selection as a2
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.domain.reference_planner import plan_reference_step
from lane_residuals.io import a2_budget_pilot as reader, development_experiment as original
from lane_residuals.workflows import a2_budget_pilot as prior, a2_budget_study as repeated
from lane_residuals.workflows import a2_heading_sensitivity as workflow
from lane_residuals.workflows.locked_development_export import write
from tests.workflows.test_a2_budget_study import synthetic_exposure


class HeadingSensitivityTests(unittest.TestCase):
    def test_equal_rms_rule_requires_separated_bands_and_interiority(self):
        probes = []
        for rms in screen.PROTOCOL["synthetic_rms_m"]:
            probes.extend([
                {"sigma_m": rms, "rho": 0., "choice": 1, "near_optimal_candidates": [1]},
                {"sigma_m": rms, "rho": .9, "choice": 3, "near_optimal_candidates": [3]},
            ])
        self.assertTrue(all(row["passes"] for row in screen._contrasts(probes, [0, 1, 2, 3])))
        self.assertFalse(any(row["passes"] for row in screen._contrasts(probes, [1, 2, 3])))
        probes[1]["near_optimal_candidates"] = [1, 3]
        findings = screen._contrasts(probes, [0, 1, 2, 3])
        self.assertEqual(findings[0]["common_within_band_candidates"], [1])
        self.assertFalse(findings[0]["passes"])
        self.assertTrue(findings[1]["passes"])

    def test_vary_heading_weight_preserves_native_command_and_quadratic_loss(self):
        speeds = (12., 18., 23., 28.)
        intervals = (.09, .12, .10)
        state = np.array([.027, -.002, .0003])
        profiles = np.random.default_rng(42).normal(0., .02, (4, 21))
        baseline = study.CONFIGS[6]
        equal_cost = baseline.weight_lateral * (.03 / .003) ** 2
        for weight in (baseline.weight_heading, *(equal_cost * f for f in screen.BALANCE_FRACTIONS)):
            config = replace(baseline, weight_heading=weight)
            k, g = a2.control_map_for_config(config, speeds[0])
            native = plan_reference_step(
                lateral_error_m=state[0], heading_error_rad=state[1], previous_curvature_correction_per_m=state[2],
                residual_profile_m=profiles[0], stations_m=np.asarray(a2.STATIONS_M), speed_mps=speeds[0],
                dt_s=.1, config=config,
            )
            self.assertAlmostEqual(float(state @ k + profiles[0] @ g), native.curvature_correction_per_m, delta=1e-10)
            def loss(profile):
                return a2.rollout_costs_for_config(profile[None], np.asarray(speeds), np.asarray(intervals),
                                                  config, a2.TASKS)["loss"].mean()

            matrix = moments.quadratic_map_for_config(speeds, intervals, config)
            self.assertAlmostEqual(loss(profiles) - loss(np.zeros_like(profiles)),
                                   float(profiles.ravel() @ matrix @ profiles.ravel()), delta=1e-10)

    def test_metadata_only_with_sealed_baseline_and_exclusive_output(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            fixture, args, source, exposed = synthetic_exposure(root)
            fixture.numeric_paths[fixture.outings[-1]].unlink()
            self.assertFalse(fixture.numeric_paths[fixture.outings[0]].exists())
            frontier = exposed["fixed_rate_candidate_indices"][-1]
            choice = {"candidate": frontier, "prefix_candidate": frontier, "status": "selected",
                      "upper_frontier": True, "prefix_agrees": True}
            frozen = {
                "revision": study.REVISION, "protocol": study.PROTOCOL, "status": repeated.FROZEN,
                "source": {**source, "consumer_git_tree": workflow.PR65_TREE,
                           "consumer_runtime_source_sha256": workflow.PR65_RUNTIME},
                "exposure_sha256": args["exposure_sha256"],
                "audit_contexts_sha256": exposed["development_evaluation_target"]["contexts_sha256"],
                "outer_held_numeric_opened": False, "inner_audit_numeric_opened": False,
                **{key: exposed[key] for key in ("experiment_sha256", "accepted_archive_set_sha256",
                                                "common_panel_sha256", "fixed_rate_candidate_indices")},
                "subsets": [
                    {"subset_index": index, "budget": row["budget"],
                     "calibration_outing_ids": row["calibration_outing_ids"],
                     "choices": {arm: choice.copy() for arm in study.PROTOCOL["arms"]}}
                    for index, row in enumerate(exposed["subset_exposure"], start=1)
                ],
            }
            folder = root / "frozen"
            folder.mkdir()
            path = folder / "choices.json"
            write(path, frozen)
            args.update(choices_receipt=path, choices_sha256=original.sha(path))
            with (patch.object(prior, "source_guard", return_value=source),
                  patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened,
                  patch.object(reader, "_read_member", wraps=reader._read_member) as members):
                bad = folder / "nonunanimous.json"
                frozen["subsets"][0]["choices"]["empirical"]["prefix_candidate"] -= 1
                write(bad, frozen)
                with self.assertRaisesRegex(RegistryError, "heading_screen_pr65_unanimous_frontier_required"):
                    workflow.preflight(**{**args, "choices_receipt": bad, "choices_sha256": original.sha(bad)})
                opened.assert_not_called()
                report = workflow.preflight(**args)
                self.assertIn(report["status"], (workflow.READY, workflow.STOPPED))
                self.assertEqual(report["status"] == workflow.STOPPED, bool(report["screen"]["stop_reasons"]))
                self.assertEqual(report["screen"]["context_count"], 60)
                self.assertEqual([row["heading_weight"] for row in report["screen"]["candidates"]],
                                 [3., 100., 200., 400., 800., 1600.])
                self.assertEqual(report["baseline_rate_candidate"], frontier)
                self.assertEqual([call.args[0].outing_id for call in opened.call_args_list], fixture.outings[1:-1])
                self.assertTrue(all(call.kwargs == {"labels": False} for call in opened.call_args_list))
                self.assertEqual({call.args[1] for call in members.call_args_list}, set(reader.METADATA))
                with self.assertRaises(FileExistsError):
                    workflow.preflight(**args)
                self.assertEqual(opened.call_count, 5)
                self.assertEqual(report["status"], workflow.STOPPED)
                parent = {**report, "source": {**source, "consumer_git_tree": workflow.PR66_INITIAL_TREE,
                                              "consumer_runtime_source_sha256": workflow.PR66_INITIAL_RUNTIME}}
                # The extension writes beside the original output, not inside it.
                parent_path = args["output"] / "initial.private.json"
                write(parent_path, parent)
                extended = workflow.preflight(**{**args, "output": root / "upper", "previous_receipt": parent_path,
                                                 "previous_sha256": original.sha(parent_path)})
                self.assertEqual(extended["revision"], screen.UPPER_REVISION)
                self.assertEqual(extended["initial_heading_sha256"], original.sha(parent_path))
                self.assertEqual(extended["screen"]["candidates"][:-1], report["screen"]["candidates"])
                self.assertEqual(extended["screen"]["candidates"][-1]["heading_weight"], 3200.)
                boundary = extended["screen"]["nominal_only_boundary"]
                self.assertEqual(boundary["heading_weight"], 6400.)
                self.assertIn("passive_probe_recovery_failed", boundary["nominal_gate_failures"])
                self.assertNotIn(boundary["candidate"], extended["screen"]["feasible_candidates"])
                self.assertTrue(all(call.kwargs == {"labels": False} for call in opened.call_args_list))
