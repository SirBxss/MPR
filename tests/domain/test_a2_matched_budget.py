"""Synthetic checks for matched policy scoring and outing-level inference."""

from importlib.util import find_spec
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_budget_pilot as pilot, a2_matched_budget as study
from lane_residuals.domain import a2_window_dependence as diagnostic, planner_parameter_selection as a2
from lane_residuals.domain.a2_joint_dynamics import native_config
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.domain.planner_parameter_design import quadratic_map_for_config
from lane_residuals.domain.temporal_planner_pilot import permute_draws

SOLVERS = find_spec("casadi") is not None and find_spec("scipy") is not None


class MatchedBudgetTests(unittest.TestCase):
    def test_compositions_and_common_donor_intersection(self):
        groups = ["five", "four", "three", "two", "one"]
        subset = study.memberships(groups)
        self.assertEqual([sum(len(row) == n for row in subset) for n in (1, 3, 5)], [5, 10, 1])
        ticks = (100_000_000, 100_000_000)
        donors = {name: [pilot.Sequence(name, 0, 0, 3, ticks)] for name in groups}
        good = pilot.Sequence("query", 0, 0, 3, ticks)
        bad = pilot.Sequence("query", 1, 3, 6, (150_000_000,) * 2)
        panel = study.common_panel([good, bad], donors)
        self.assertEqual(panel.contexts, (good,))
        self.assertEqual(set(panel.support["rejected_contexts"][0]["unsupported_donor_outings"]), set(groups))
        with self.assertRaisesRegex(RegistryError, "empty_query_outing"):
            study.common_panel([bad], donors)

    @unittest.skipUnless(SOLVERS, "requires the joint-optimization extra")
    def test_fixed_catalogue_and_batched_scores_match_native(self):
        seq = pilot.Sequence("a", 0, 0, 3, (99_000_000, 101_000_000))
        panel = pilot.Panel((seq,), ({},), {})
        conditions = np.zeros((3, 6))
        conditions[:, 0] = [20., 16., 21.]
        scorer = study.CalibrationScorer(panel, conditions, np.array([0, 3]))
        z = (1.3, .7)
        draws = np.random.default_rng(42).normal(0, .03, (64, 3, 21))
        expected = a2.rollout_costs_for_config(draws, conditions[:, 0], seq.intervals(), native_config(z), a2.TASKS)
        components = np.column_stack([expected[key].mean(axis=1) for key in a2.COMPONENTS])
        np.testing.assert_allclose(scorer.draws(z, draws.transpose(1, 0, 2)), components, atol=1e-12, rtol=1e-12)
        native = study.native_nominal([seq], conditions[:, 0], native_config(z), scorer.anchor)
        self.assertEqual(scorer.gate(z)["failures"], native["failures"])

        def gate(coordinates):
            return {"failures": [] if coordinates[1] < .6 else ["synthetic_limit"]}

        with patch.object(study.joint, "STEP", 1.), patch.object(study.joint, "SOBOL_POWER", 2):
            catalogue = study.feasible_catalogue(gate)
        self.assertTrue(all(not gate(z)["failures"] for z in catalogue))
        self.assertTrue(any(0.59999 <= z[1] < .6 for z in catalogue))
        picked = study.select_calibration(scorer, [(0., 0.), z], {"fixture": draws}, lambda i: i == 1)
        self.assertEqual(picked["fixture"]["candidate"], 1)

    @unittest.skipUnless(SOLVERS, "requires the joint-optimization extra")
    def test_inference_averages_compositions_within_outings(self):
        memberships = study.memberships(list("abcde"))
        trials = [{"budget": len(s), "choices": {
            "one_state_ar": {"status": "selected", "candidate": 0},
            "empirical_windows": {"status": "selected", "candidate": int(len(s) != 5)},
        }} for s in memberships]
        outings = {str(i): {
            0: {"observed": {"loss": 11. + i}, "nominal": {"failures": []}},
            1: {"observed": {"loss": 12. + i}, "nominal": {"failures": []}},
        } for i in range(5)}
        report = study.summarize(trials, outings)
        self.assertEqual(report["outings"], 5)
        self.assertTrue(report["budgets"]["1"]["relative_data_efficiency_supported"])
        self.assertEqual(report["budgets"]["3"]["methods"]["one_state_ar"]["expected_subsets"], 10)
        self.assertEqual(report["budgets"]["5"]["methods"]["one_state_ar"]["decision"], "descriptive_full_budget")
        small = study.summarize(trials, {key: outings[key] for key in ("0", "1")})
        self.assertEqual(small["budgets"]["1"]["methods"]["one_state_ar"]["decision"], "descriptive_few_outings")
        trials[0]["choices"]["one_state_ar"] = {"status": "fit_not_converged"}
        partial = study.summarize(trials, outings)
        self.assertEqual(partial["budgets"]["1"]["methods"]["one_state_ar"]["decision"], "incomplete_fits")
        self.assertFalse(partial["budgets"]["1"]["methods"]["one_state_ar"]["non_inferior"])
        self.assertFalse(partial["budgets"]["1"]["relative_data_efficiency_supported"])
        outings["0"][0]["nominal"]["failures"] = ["nominal_gate"]
        rejected = study.summarize(trials, outings)
        self.assertEqual(rejected["budgets"]["3"]["methods"]["one_state_ar"]["decision"], "nominal_gate_failed")
        self.assertFalse(rejected["budgets"]["3"]["methods"]["one_state_ar"]["non_inferior"])

    @unittest.skipUnless(SOLVERS, "requires the joint-optimization extra")
    def test_efficiency_requires_non_inferiority_and_equal_budget_window_shortfall(self):
        trials = [{"budget": len(subset), "choices": {
            "one_state_ar": {"status": "selected", "candidate": 2},
            "empirical_windows": {"status": "selected", "candidate": int(len(subset) != 5)},
        }} for subset in study.memberships(list("abcde"))]
        outings = {str(i): {index: {"observed": {"loss": loss}, "nominal": {"failures": []}}
                            for index, loss in enumerate((100., 110., 97.8 + .1 * i))} for i in range(5)}
        budget = study.summarize(trials, outings)["budgets"]["1"]
        ar = budget["methods"]["one_state_ar"]
        self.assertLess(ar["interval"][0], -study.MARGIN)
        self.assertLess(-study.MARGIN, ar["interval"][1])
        self.assertTrue(ar["non_inferior"])
        self.assertTrue(budget["relative_data_efficiency_supported"])
        for outcome in outings.values():
            outcome[1]["observed"]["loss"] = 100.
        self.assertFalse(study.summarize(trials, outings)["budgets"]["1"]["relative_data_efficiency_supported"])
        for outcome in outings.values():
            outcome[1]["observed"]["loss"] = 110.
            outcome[2]["observed"]["loss"] = 102.1
        missed = study.summarize(trials, outings)["budgets"]["1"]
        self.assertFalse(missed["methods"]["one_state_ar"]["non_inferior"])
        self.assertFalse(missed["relative_data_efficiency_supported"])

    def test_shuffle_preserves_frame_profiles_and_only_shifts_cross_covariance(self):
        rng = np.random.default_rng(41)
        windows = rng.normal(0, .04, (64, 4, 21))
        windows[:, 1:] += .8 * windows[:, :1]
        shuffled = permute_draws(windows, np.array([0, 4]), diagnostic.SHUFFLE_SEEDS[0])
        for i in range(4):
            first = sorted(tuple(row) for row in windows[:, i])
            second = sorted(tuple(row) for row in shuffled[:, i])
            self.assertEqual(first, second)
        kernel = quadratic_map_for_config((20.,) * 4, (.1,) * 3, a2.BASE)
        intact = diagnostic.projected_terms(kernel, windows)
        change = diagnostic.projected_terms(kernel, shuffled) - intact
        np.testing.assert_allclose(change[:2], 0., atol=1e-12)
        self.assertAlmostEqual(change[2], change[3], places=12)
        self.assertNotAlmostEqual(change[3], 0., places=6)
        native = a2.rollout_costs_for_config(windows, np.full(4, 20.), np.full(3, .1), a2.BASE, np.zeros((1, 3)))
        self.assertAlmostEqual(intact[-1], native["loss"].mean(), places=12)


if __name__ == "__main__":
    unittest.main()
