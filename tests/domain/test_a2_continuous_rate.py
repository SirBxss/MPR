"""Numerical checks of rate landscapes, nominal boundaries and matched scores."""

from dataclasses import replace
import unittest

import numpy as np

from lane_residuals.domain import a2_continuous_rate as rate
from lane_residuals.domain import planner_parameter_selection as a2


class ContinuousRateTests(unittest.TestCase):
    def test_detects_two_bounded_basins_and_flat_regions(self):
        def objective(x):
            feasible = 10.37 <= x <= 12.86 or 14.19 <= x <= 16.86
            two_basins = min((x - 11.63) ** 2 + 1, (x - 15.58) ** 2 + 1.2)
            result = np.zeros((2, 64, 4))
            result[0, :, -1] = two_basins
            result[1, :, -1] = .5
            return rate.RatePoint({"failures": [] if feasible else ["tracking"]}, {"model": result})

        result = rate.inspect_landscape(objective, ("model",))
        self.assertEqual(len(result["feasibility_boundaries"]), 4)
        self.assertEqual(len(result["feasible_log2_intervals"]), 2)
        self.assertFalse(any(result["bracket_edge_feasible"]))
        for edge, target in zip(result["feasibility_boundaries"], (10.37, 12.86, 14.19, 16.86)):
            self.assertLessEqual(abs(edge["passing_log2"] - target), rate.LOG_RESOLUTION)
            self.assertTrue(objective(edge["passing_log2"]).feasible)
            self.assertFalse(objective(edge["failing_log2"]).feasible)
        total = result["curves"]["model"]["total"]
        self.assertEqual(len(total["local_minima"]), 2)
        self.assertAlmostEqual(total["continuous_log2"], 11.63, places=4)
        self.assertLess(total["continuous_loss"], total["grid_loss"])
        self.assertEqual(total["selected_position"], "interior")
        paired = result["curves"]["model"]["paired"]
        self.assertEqual(len(paired["flat_log2_regions"]), 2)
        self.assertIn("wide_near_best_region", paired["resolution_flags"])
        self.assertEqual([row["weight"] for row in result["points"] if row["matched_grid_rate"]], list(rate.GRID))

    def test_retains_boundary_and_resolution_diagnostics(self):
        def objective(x):
            draws = np.full((2, 64, 4), 20 - x)
            draws[:, :32] = 4 + x
            return rate.RatePoint({"failures": [] if x >= 10.9 else ["peak"]}, {"model": draws})

        # Monotone total objective and a reversed 32-draw preference.
        def decreasing(x):
            point = objective(x)
            point.draw_scores["model"][:, 32:] -= x
            return point

        result = rate.inspect_landscape(decreasing, ("model",))
        total = result["curves"]["model"]["total"]
        self.assertEqual(total["continuous_log2"], rate.HIGH)
        self.assertEqual(total["selected_position"], "declared_bracket_edge")
        self.assertAlmostEqual(total["prefix_scan_log2"], 10.9, places=4)
        self.assertIn("draw_prefix_unresolved", total["resolution_flags"])
        self.assertEqual(result["bracket_edge_feasible"], [False, True])
        self.assertFalse(total["local_minima"])

    def test_gate_boundary_reports_the_adjacent_failure(self):
        bound = 14.36

        def objective(x):
            scores = np.full((2, 64, 4), 20 - x)
            return rate.RatePoint({"failures": [] if x <= bound else ["tracking"]}, {"model": scores})

        result = rate.inspect_landscape(objective, ("model",))
        total = result["curves"]["model"]["total"]
        self.assertEqual(total["selected_position"], "gate_boundary")
        self.assertEqual(total["adjacent_gate_failures"], ["tracking"])
        self.assertLessEqual(bound - total["continuous_log2"], rate.LOG_RESOLUTION)
        self.assertGreaterEqual(bound, total["continuous_log2"])

    def test_reports_entire_infeasible_bracket(self):
        point = rate.RatePoint({"failures": ["tracking"]}, {"model": np.ones((2, 1, 4))})
        result = rate.inspect_landscape(lambda _: point, ("model",))
        self.assertFalse(result["scan_has_feasible_points"])
        self.assertIsNone(result["curves"]["model"]["total"]["continuous_log2"])
        self.assertGreaterEqual(len(result["points"]), rate.FINE_STEPS + 1)

    def test_components_match_independent_native_rollouts(self):
        rng = np.random.default_rng(814)
        speeds = np.array([14., 14.5, 15., 18., 18.5, 19.])
        contexts = [{"outing_id": name, "start_row": i, "stop_row": i + 3,
                     "interval_ns": [105_000_000, 98_000_000]}
                    for name, i in [("a", 0), ("b", 3)]]
        bank = {arm: rng.normal(0, .04, (64, 6, 21)) for arm in rate.ARMS[1:]}
        bank = {"zero_disturbance": np.zeros((1, 6, 21)), **bank}
        score = rate.frozen_evaluator(bank, speeds, contexts, [1., 1.])(13.)
        config = replace(a2.BASE, weight_curvature_rate=8192.)
        for arm in ("empirical_windows", "conditional_flow", "zero_disturbance"):
            for index, tasks in enumerate((a2.TASKS, np.zeros((1, 3)))):
                separate = [a2.rollout_costs_for_config(bank[arm][:, i:i + 3], speeds[i:i + 3],
                            np.array([.105, .098]), config, tasks) for i in [0, 3]]
                expected = np.stack([np.mean([r[key].mean(axis=1) for r in separate], axis=0)
                                     for key in a2.COMPONENTS], axis=1)
                np.testing.assert_allclose(score.draw_scores[arm][index], expected, rtol=2e-14, atol=1e-14)
        self.assertEqual(score.loss("zero_disturbance", 1), 0.)

    def test_evaluation_visits_only_frozen_policies(self):
        requested = []

        def eval_point(x):
            requested.append(x)
            draws = np.tile(np.arange(64)[:, None], (2, 1, 4)).astype(float) + x
            return rate.RatePoint({"failures": []}, {arm: draws for arm in rate.ARMS})

        landscape = {"curves": {arm: {"total": {
            "grid_log2": 14., "continuous_log2": 14. if arm == "empirical_windows" else 15.5,
            "selected_position": "interior", "resolution_flags": [],
        }} for arm in rate.ARMS}}
        result = rate.evaluate_frozen(landscape, eval_point)
        self.assertEqual(set(requested), {14., 15.5})
        self.assertEqual(result["empirical"]["continuous_minus_grid_loss"], 1.5)
        self.assertEqual(result["empirical"]["paired_monte_carlo_standard_error"], 0.)
        self.assertFalse(result["empirical"]["identical_policy"])
        self.assertTrue(result["empirical_windows"]["identical_policy"])
        self.assertEqual(result["empirical_windows"]["continuous_minus_grid_loss"], 0.)
