"""Check native Riccati, fixed-bank gradients and the two-dimensional solver."""

from dataclasses import replace
from importlib.util import find_spec
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_continuous_rate as rate, a2_joint_weights as joint
from lane_residuals.domain import planner_parameter_selection as a2
from lane_residuals.domain.a2_joint_dynamics import BASE_WEIGHTS, JointEvaluator, JointPoint, Nominal, RiccatiMap
from lane_residuals.domain.artifact_registry import RegistryError

SOLVER_INSTALLED = find_spec("casadi") is not None and find_spec("scipy") is not None


def synthetic_panel():
    speeds = np.array([14., 14.5, 15., 18., 18.5, 19., 19.5, 20., 25., 24., 24.5, 24.9])
    contexts = [{"outing_id": name, "start_row": lo, "stop_row": hi,
                 "interval_ns": [98_000_000 + j * 2_000_000 for j in range(hi - lo - 1)]}
                for name, lo, hi in [("a", 0, 3), ("b", 3, 8), ("a", 8, 12)]]
    rng = np.random.default_rng(814)
    bank = {"zero_disturbance": np.zeros((1, len(speeds), 21)),
            **{arm: rng.normal(0., .04 + i * .01, (64, len(speeds), 21)) for i, arm in enumerate(rate.ARMS[1:])}}
    return bank, speeds, contexts, [1., 1.]


@unittest.skipUnless(SOLVER_INSTALLED, "install the joint-optimization extra")
class JointDynamicsTests(unittest.TestCase):
    def test_control_map_matches_native_across_both_weights_and_speed_range(self):
        speeds = np.array([a2.BASE.minimum_speed_mps, 10., 19.13, 30., 40.])
        symbolic = RiccatiMap(speeds)
        for z in [(0., 0.), (-4., -2.), (4., 5.), (-1.75, 4.1), (2.1, -1.5)]:
            with self.subTest(z=z):
                h, r = BASE_WEIGHTS * np.exp2(z)
                native = replace(a2.BASE, weight_curvature=h, weight_curvature_rate=r)
                expected = [np.concatenate(a2.control_map_for_config(native, v)) for v in speeds]
                derivative = symbolic(z, True)
                np.testing.assert_allclose(derivative[..., 0], expected, atol=1e-14, rtol=2e-13)
                for i, shift in enumerate(1e-5 * np.eye(2)):
                    fd = (symbolic(tuple(z + shift), False) - symbolic(tuple(z - shift), False))[..., 0] / 2e-5
                    np.testing.assert_allclose(derivative[..., i + 1], fd, atol=1e-10, rtol=1e-6)

    def test_independent_native_rollout_components_at_joint_weight(self):
        bank, speeds, contexts, anchor = synthetic_panel()
        evaluator = JointEvaluator(bank, speeds, contexts, anchor)
        z = (-2.05, 2.8)
        h, r = BASE_WEIGHTS * np.exp2(z)
        config = replace(a2.BASE, weight_curvature=h, weight_curvature_rate=r)
        result = evaluator(z)
        for arm in rate.ARMS:
            for name, tasks in [("total", a2.TASKS), ("paired", np.zeros((1, 3)))]:
                expected = 0.
                for weight, row in zip((.25, .5, .25), contexts):
                    lo, hi = row["start_row"], row["stop_row"]
                    raw = a2.rollout_costs_for_config(bank[arm][:, lo:hi], speeds[lo:hi],
                                                     np.array(row["interval_ns"]) / 1e9, config, tasks)
                    expected += weight * np.stack([raw[c].mean(axis=1) for c in a2.COMPONENTS], axis=1)
                np.testing.assert_allclose(result.samples(arm, name)[..., 0], expected, rtol=1e-12, atol=1e-12)
        self.assertEqual(result.nominal.gate["failures"], evaluator.native_gate(z))

    def test_complete_native_stage1_slice_and_outer_gradient(self):
        inputs = synthetic_panel()
        reference = rate.inspect_landscape(rate.frozen_evaluator(*inputs))
        evaluation = JointEvaluator(*inputs)
        result = joint.verify_stage1_slice(evaluation, reference)
        self.assertEqual(result["points"], len(reference["points"]))
        self.assertLess(result["max_component_error"], 1e-10)
        self.assertLess(result["max_gate_margin_error"], 1e-10)
        self.assertTrue(joint.verify_gradients(evaluation, joint.stage1_choices(reference))["passed"])
        reference["points"][0]["scores"]["conditional_flow"]["paired"]["32"][0] += .001
        with self.assertRaisesRegex(RegistryError, "joint_stage1_slice_loss_changed"):
            joint.verify_stage1_slice(evaluation, reference)

    def test_native_check_rejects_an_off_slice_draw_error(self):
        inputs = synthetic_panel()
        evaluator, native = JointEvaluator(*inputs), rate.native_config_evaluator(*inputs)
        z = (-2.05, 2.8)
        proof = joint.verify_native_points(evaluator, native, [z, z])
        self.assertTrue(proof["passed"])
        self.assertEqual(len(proof["checks"]), 1)
        self.assertLess(proof["checks"][0]["max_draw_component_error"], 1e-10)

        def altered(config):
            expected = native(config)
            expected.draw_scores["empirical"][0, 0, 0] += .001
            expected.draw_scores["empirical"][0, 1, 0] -= .001
            return expected

        with self.assertRaisesRegex(RegistryError, "joint_native_rollout_loss_changed"):
            joint.verify_native_points(evaluator, altered, [z])


class KnownLandscape:
    """One smooth constrained optimum per arm plus an exactly flat diagnostic."""

    def __init__(self):
        self.calls = dict(nominal=0, objective=0, differentiated=0)

    def native_gate(self, z):
        return [] if z[1] <= 1 + .25 * z[0] else ["outing_tracking_over_original_grid_allowance"]

    def __call__(self, z, *, differentiated=False, nominal_only=False, arm=None):
        self.calls["nominal"] += 1
        self.calls["differentiated"] += differentiated
        a, b = z
        values = np.array([[1 + .25 * a - b, .25, -1.], [1., 0., 0.], [1., 0., 0.], [1., 0., 0.]])
        width = 3 if differentiated else 1
        rows = tuple((name, slice(i, i + 1)) for i, name in enumerate(
            ("outing_tracking", "passive_recovery", "nominal_acceleration", "nominal_jerk")))
        nominal = Nominal({"failures": self.native_gate(z)}, values[:, :width], np.zeros((3, width)), rows, (2, 3))
        if nominal_only:
            return nominal
        self.calls["objective"] += 1
        samples = {}
        for i, name in enumerate(rate.ARMS):
            if arm is not None and name != arm:
                continue
            da, db = a - (.5 - .125 * i), b - (0. if i == 0 else 2.)
            # Keep each arm's own optimum distinct and make the objective coupled.
            metrics = np.array([[1 + da**2 + db**2 + .25 * da * db,
                                 2 * da + .25 * db, 2 * db + .25 * da], [0., 0., 0.], [0., 0., 0.]])
            samples[name] = np.repeat(metrics[None, :, :width], 1 if i == 0 else 64, axis=0)
        return JointPoint(nominal, samples)


@unittest.skipUnless(SOLVER_INSTALLED, "install the joint-optimization extra")
class JointSearchTests(unittest.TestCase):
    def test_analytic_optima_with_inactive_and_active_constraints(self):
        points = KnownLandscape()
        baseline = dict.fromkeys(rate.ARMS, (0., 0.))
        self.assertTrue(joint.verify_gradients(points, baseline)["passed"])
        with patch.object(joint, "STEP", 1.), patch.object(joint, "SOBOL_POWER", 3):
            result = joint.search(points, baseline)
        self.assertEqual(np.array(result["mesh_feasible"]).shape, (9, 8))
        self.assertEqual(len(result["feasible_components"]), 1)
        self.assertTrue(result["observed_feasible_transitions"])
        selected = result["choices"]
        self.assertEqual(selected["zero_disturbance"]["position"], "interior")
        np.testing.assert_allclose(selected["zero_disturbance"]["selected_log2"], [.5, 0.], atol=2e-5)
        for i, arm in enumerate(rate.ARMS[1:], 1):
            row = selected[arm]
            a0 = .5 - .125 * i
            expected_a = (2 * a0 + .5 + .25 + .0625 * a0) / 2.25
            actual_a, actual_b = row["selected_log2"]
            self.assertAlmostEqual(actual_a, expected_a, delta=5e-5)
            self.assertAlmostEqual(actual_b, 1 + .25 * actual_a, delta=1e-5)
            self.assertEqual(row["active_nominal_gates"], ["outing_tracking"])
            self.assertTrue(row["nearby_nominal_failure_probes"])
            self.assertGreaterEqual(len(row["local_runs"]), 2)
            self.assertAlmostEqual(row["landscape"]["total"]["max_abs_mixed_loss_difference"], .25)
        comparisons = joint.score_frozen(points, selected, baseline)
        self.assertEqual(comparisons["empirical_windows"]["window_law_joint_minus_window_selection"]["loss_difference"], 0.)
        self.assertLess(comparisons["empirical"]["own_law_joint_minus_stage1"]["loss_difference"], 0.)

    def test_flat_relative_slopes_and_connected_near_best_region(self):
        axes = (np.arange(4), np.arange(4))
        feasible = np.ones((4, 4), dtype=bool)
        result = joint._landscape_diagnostics(np.full((4, 4), 2.), feasible, axes, 2.)
        self.assertEqual(result["flat_adjacent_edges"], 24)
        self.assertEqual(result["near_best_components"][0]["count"], 16)
        self.assertEqual(result["near_best_span_log2"], [3., 3.])
        self.assertEqual(result["max_abs_mixed_loss_difference"], 0.)

    def test_resolution_flags_use_declared_per_axis_limits(self):
        row = dict(selected_log2=(0., 0.), coarse_mesh_choice_log2=(.5, .5),
                   prefix_choice_among_arm_candidate_pool_log2=(0., -.501),
                   tolerance_displacement_log2=2 * rate.LOG_RESOLUTION,
                   landscape={"total": {"near_best_span_log2": [1., 1.01]}})
        self.assertEqual(joint._resolution_flags(row),
                         ["draw_prefix_unresolved", "solver_tolerance_sensitive", "wide_near_best_region"])
        row["coarse_mesh_choice_log2"] = None
        row["landscape"]["total"]["near_best_span_log2"] = None
        self.assertIn("coarse_scan_unresolved", joint._resolution_flags(row))
        self.assertIn("near_best_region_unresolved_on_mesh", joint._resolution_flags(row))

    def test_refinement_adds_newly_active_peak_row(self):
        class ChangingPeak(KnownLandscape):
            def native_gate(self, z):
                return [] if z[1] <= .5 else ["nominal_peak_envelope_failed"]

            def __call__(self, z, *, differentiated=False, nominal_only=False, arm=None):
                point = super().__call__(z, differentiated=differentiated, arm=arm)
                rows = (("outing_tracking", slice(0, 1)), ("passive_recovery", slice(1, 2)),
                        ("nominal_acceleration", slice(2, 3)), ("nominal_jerk", slice(3, 5)))
                values = np.array([[1., 0., 0.]] * 3 + [[.25, 0., 0.], [.5 - z[1], 0., -1.]])
                width = 3 if differentiated else 1
                peak = 3 if z[1] <= .25 else 4
                nominal = Nominal(point.nominal.gate, values[:, :width], np.zeros((3, width)), rows, (2, peak))
                return nominal if nominal_only else JointPoint(nominal, point.draws)

        evaluator = ChangingPeak()
        start = (0., 0.)
        picked, result = joint._refine(evaluator, "empirical", start, 1e-8, lambda z: not evaluator.native_gate(z))
        self.assertEqual(result["passes"][0]["added_peak_rows"], [4])
        self.assertGreaterEqual(len(result["passes"]), 2)
        self.assertFalse(evaluator.native_gate(picked))
        self.assertAlmostEqual(picked[1], .5, delta=rate.LOG_RESOLUTION)


if __name__ == "__main__":
    unittest.main()
