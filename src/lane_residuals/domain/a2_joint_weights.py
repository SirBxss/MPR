"""Global exploration and constrained refinement of two native controller weights."""

from functools import lru_cache
import time
from typing import Callable, Iterable, Sequence

import numpy as np

from . import a2_continuous_rate as stage1, planner_parameter_selection as a2
from .a2_joint_dynamics import BASE_WEIGHTS, BOUNDS, JointEvaluator, native_config
from .artifact_registry import require
from .reference_planner import ReferencePlannerConfig

REVISION = "a2-joint-weights-v2"
SCOPE = stage1.SCOPE
STEP = .25
SOBOL_SEED = 193405
SOBOL_POWER = 6
FD_STEP = 1e-5
PARITY_ATOL = 1e-10
PARITY_RTOL = 1e-10
FD_ATOL = 1e-8
FD_RTOL = 5e-5
REFINE_TOLS = (1e-8, 1e-11)
ACTIVE_TOL = 1e-6
GATE_PROBE_STEP = 2 * stage1.LOG_RESOLUTION
STARTS = 4
CUT_PASSES = 3
SOLVER_ITERS = 32
BASE_POINT = (0., 0.)
COUNTS = (stage1.PROTOCOL["draws"], stage1.PROTOCOL["prefix_draws"])
RESOLUTION_LIMITS = {"coarse_or_prefix_displacement": 2 * STEP,
                     "solver_tolerance_displacement": stage1.LOG_RESOLUTION,
                     "near_best_span": stage1.NEAR_BEST_SPAN_LIMIT}
PROTOCOL = {
    "revision": REVISION, "scope": SCOPE, "stage1_revision": stage1.REVISION,
    "coordinates": ["log2_effort_ratio", "log2_curvature_change_ratio"],
    "base_weights": BASE_WEIGHTS.tolist(), "bounds_log2": [list(x) for x in BOUNDS],
    "mesh_step_log2": STEP, "coarse_mesh_step_log2": 2 * STEP,
    "sobol_seed": SOBOL_SEED, "sobol_points": 2 ** SOBOL_POWER,
    "gate_boundary_tolerance_log2": stage1.LOG_RESOLUTION, "active_slack_tolerance": ACTIVE_TOL,
    "nearby_gate_probe_step_log2": GATE_PROBE_STEP, "resolution_limits_log2": RESOLUTION_LIMITS,
    "resolution_displacement": "maximum_absolute_coordinate_change",
    "finite_difference_step": FD_STEP, "finite_difference_atol": FD_ATOL, "finite_difference_rtol": FD_RTOL,
    "stage1_slice_atol": PARITY_ATOL, "stage1_slice_rtol": PARITY_RTOL,
    "joint_native_parity": "all_arms_responses_and_draws_at_gradient_probes_and_selected_coordinates",
    "local_solver": "SLSQP_with_exact_constraint_row_gradients_and_peak_row_separation",
    "starts": STARTS, "iterations_per_pass": SOLVER_ITERS, "maximum_cut_passes": CUT_PASSES,
    "solver_tolerances": list(REFINE_TOLS), "near_best_relative_margin": stage1.PRACTICAL_BAND,
    "responses": list(stage1.RESPONSE_NAMES), "components": list(a2.COMPONENTS),
    "prefixes": list(COUNTS), "arms": list(stage1.ARMS),
    "primary": "fixed_a2_total_loss_preserving_stage1_nominal_gates",
    "selection_seed": stage1.PROTOCOL["selection_seed"], "evaluation_seed": stage1.EVALUATION_SEED,
}


def _key(z) -> tuple[float, float]:
    return float(z[0]), float(z[1])


def stage1_choices(landscape: dict) -> dict[str, tuple[float, float]]:
    """Lift the Stage 1 selections to their fixed-effort slice."""
    return {arm: (0., landscape["curves"][arm]["total"]["continuous_log2"] - stage1.DEFAULT)
            for arm in stage1.ARMS}


def _all_components(point) -> np.ndarray:
    return np.array([[[point.metrics(arm, count, response) for count in COUNTS]
                      for response in stage1.RESPONSE_NAMES] for arm in stage1.ARMS])


def _gate_margin_error(actual: dict, expected: dict, check: str) -> float:
    require(actual["failures"] == expected["failures"], check + "_gate_changed")
    maximum = 0.
    for key in ("nominal_tracking_by_outing", "tracking_slack_by_outing",
                "passive_ratio_slack", "peak_slack_acceleration_jerk"):
        value, target = np.asarray(actual[key]), np.asarray(expected[key])
        require(value.shape == target.shape and np.allclose(value, target, rtol=PARITY_RTOL, atol=PARITY_ATOL),
                check + "_gate_margin_changed")
        maximum = max(maximum, float(np.max(np.abs(value - target))))
    return maximum


def verify_stage1_slice(evaluator: JointEvaluator, landscape: dict) -> dict:
    """Check all sealed Stage 1 points, including the refined edges and prefixes."""
    max_component_error, max_gate_error = 0., 0.
    for row in landscape["points"]:
        point = evaluator((0., row["log2_weight"] - stage1.DEFAULT))
        expected = np.asarray([[[row["scores"][arm][response][str(count)] for count in COUNTS]
                                for response in stage1.RESPONSE_NAMES] for arm in stage1.ARMS])
        values = _all_components(point)[..., 0]
        require(values.shape == expected.shape and np.allclose(values, expected, rtol=PARITY_RTOL, atol=PARITY_ATOL),
                "joint_stage1_slice_loss_changed")
        require(point.nominal.feasible == row["feasible"], "joint_stage1_slice_gate_changed")
        max_component_error = max(max_component_error, float(np.max(np.abs(values - expected))))
        max_gate_error = max(max_gate_error, _gate_margin_error(point.nominal.gate, row["nominal"], "joint_stage1_slice"))
    require(bool(landscape["points"]), "joint_missing_stage1_slice")
    return {"points": len(landscape["points"]), "max_component_error": max_component_error,
            "max_gate_margin_error": max_gate_error, "choices_log2": stage1_choices(landscape)}


def verify_native_points(evaluator: JointEvaluator,
                         native: Callable[[ReferencePlannerConfig], stage1.RatePoint],
                         coordinates: Iterable[Sequence[float]]) -> dict:
    """Compare all draw-level scores and nominal gates to the native rollout."""
    checks = []
    for point in sorted({_key(z) for z in coordinates}):
        joint = evaluator(point)
        expected = native(native_config(point))
        maximum = 0.
        for arm in stage1.ARMS:
            for name, scores in zip(stage1.RESPONSE_NAMES, expected.draw_scores[arm]):
                values = joint.samples(arm, name)[..., 0]
                require(values.shape == scores.shape and np.allclose(values, scores, rtol=PARITY_RTOL, atol=PARITY_ATOL),
                        "joint_native_rollout_loss_changed")
                maximum = max(maximum, float(np.max(np.abs(values - scores))))
        margin_error = _gate_margin_error(joint.nominal.gate, expected.gate, "joint_native_rollout")
        checks.append({"log2": point, "max_draw_component_error": maximum,
                       "max_gate_margin_error": margin_error, "feasible": joint.nominal.feasible})
    require(bool(checks), "joint_native_rollout_missing_points")
    return {"passed": True, "checks": checks}


def verify_gradients(evaluator: JointEvaluator, anchors: dict) -> dict:
    """Check each law and each smooth constraint row before starting a search."""
    points = sorted({BASE_POINT, (-1.5, 2.), (1.5, .5), *anchors.values()})
    lower, upper = np.asarray(BOUNDS).T
    records = []
    for requested in points:
        z = np.clip(requested, lower + 2 * FD_STEP, upper - 2 * FD_STEP)
        point = evaluator(_key(z), differentiated=True)
        objective_errors, gate_errors = [], []
        for axis, step in enumerate(FD_STEP * np.eye(2)):
            plus, minus = [evaluator(_key(x)) for x in (z + step, z - step)]
            difference = (_all_components(plus)[..., 0] - _all_components(minus)[..., 0]) / (2 * FD_STEP)
            derivative = _all_components(point)[..., axis + 1]
            gates = (plus.nominal.constraints[:, 0] - minus.nominal.constraints[:, 0]) / (2 * FD_STEP)
            gate_derivative = point.nominal.constraints[:, axis + 1]
            require(np.allclose(derivative, difference, rtol=FD_RTOL, atol=FD_ATOL), "joint_outer_gradient_failed")
            require(np.allclose(gate_derivative, gates, rtol=FD_RTOL, atol=FD_ATOL), "joint_constraint_gradient_failed")
            objective_errors.append(float(np.max(np.abs(derivative - difference))))
            gate_errors.append(float(np.max(np.abs(gate_derivative - gates))))
        records.append({"log2": z.tolist(), "objective_max_error": objective_errors, "constraint_max_error": gate_errors,
                        "feasible": point.nominal.feasible})
    return {"passed": True, "checks": records}


def _log2_displacement(left, right) -> float:
    return float(np.max(np.abs(np.subtract(left, right))))


def _passing_end(passed, failed, feasible: Callable) -> tuple[tuple, tuple]:
    """Bisect a pass/fail bracket and retain its admissible side."""
    while _log2_displacement(passed, failed) > stage1.LOG_RESOLUTION:
        middle = _key((np.asarray(passed) + failed) / 2)
        if feasible(middle):
            passed = middle
        else:
            failed = middle
    return passed, failed


def _refine(evaluator: JointEvaluator, arm: str, seed: tuple, tolerance: float,
            feasible: Callable) -> tuple:
    """Run SLSQP on smooth rows and separate any missing peak constraints."""
    from scipy.optimize import minimize

    lower, upper = np.asarray(BOUNDS).T

    @lru_cache(maxsize=12)
    def score(z):
        return evaluator(z, differentiated=True, arm=arm)

    initial = score(seed)
    scale = max(abs(float(initial.metrics(arm, COUNTS[0])[-1, 0])), 1.)
    mandatory = initial.nominal.gate_rows[1][1].stop
    rows = set(range(mandatory)) | set(initial.nominal.peak_indices)
    start, candidate = seed, seed
    passes = []
    for _ in range(CUT_PASSES):
        active_rows = np.array(sorted(rows))

        def objective(x):
            loss = score(_key(np.clip(x, lower, upper))).metrics(arm, COUNTS[0])[-1] / scale
            return float(loss[0]), loss[1:]

        def slacks(x):
            return score(_key(np.clip(x, lower, upper))).nominal.constraints[active_rows]

        result = minimize(objective, start, jac=True, method="SLSQP", bounds=BOUNDS,
                          constraints=[{"type": "ineq", "fun": lambda x: slacks(x)[:, 0],
                                        "jac": lambda x: slacks(x)[:, 1:]}],
                          options={"ftol": tolerance, "maxiter": SOLVER_ITERS})
        require(np.isfinite(result.x).all(), "joint_nonfinite_local_proposal")
        candidate = _key(np.clip(result.x, lower, upper))
        point = score(candidate)
        missing = {i for i in point.nominal.peak_indices if point.nominal.constraints[i, 0] < 0 and i not in rows}
        passes.append({"success": bool(result.success), "status": int(result.status),
                       "message": str(result.message), "point_log2": candidate, "iterations": int(result.nit),
                       "evaluations": int(result.nfev), "rows": len(rows), "added_peak_rows": sorted(missing),
                       "minimum_smooth_slack": float(point.nominal.constraints[:, 0].min()),
                       "gate_failures": point.nominal.gate["failures"]})
        if not missing:
            break
        rows.update(missing)
        start = candidate
    repaired = not feasible(candidate)
    accepted = _passing_end(seed, candidate, feasible)[0] if repaired else candidate
    return accepted, {"seed_log2": seed, "tolerance": tolerance, "passes": passes,
                      "full_gate_restoration": repaired, "admissible_point_log2": accepted}


def _groups(mask: np.ndarray, axes: tuple[np.ndarray, np.ndarray]) -> list[dict]:
    from scipy.ndimage import find_objects, label

    labels, _ = label(mask)
    return [{"count": int(np.count_nonzero(labels[slices] == index)),
             "extent_log2": [[float(axis[span.start]), float(axis[span.stop - 1])]
                             for axis, span in zip(axes, slices)]}
            for index, slices in enumerate(find_objects(labels), start=1)]


def _sample_minima(loss: np.ndarray, feasible: np.ndarray) -> np.ndarray:
    from scipy.ndimage import minimum_filter

    masked = np.where(feasible, loss, np.inf)
    neighbor = minimum_filter(masked, size=3, mode="constant", cval=np.inf)
    return feasible & (masked <= neighbor + a2.PROTOCOL["numerical_tie_tolerance"])


def _landscape_diagnostics(loss: np.ndarray, feasible: np.ndarray, axes: tuple[np.ndarray, np.ndarray], best: float):
    tolerance = a2.PROTOCOL["numerical_tie_tolerance"]
    minima = _sample_minima(loss, feasible)
    near = feasible & (loss <= best * (1 + stage1.PRACTICAL_BAND) + tolerance)
    flat_vertices = np.zeros_like(feasible)
    flat_count = 0
    for axis in (0, 1):
        a, b = [m.swapaxes(0, axis) for m in (loss, feasible)]
        slopes = np.abs(np.diff(a, axis=0)) / (STEP * np.maximum(np.maximum(np.abs(a[1:]), np.abs(a[:-1])), 1e-12))
        flat = (slopes <= stage1.FLAT_SLOPE) & b[1:] & b[:-1]
        marks = flat_vertices.swapaxes(0, axis)
        marks[:-1] |= flat
        marks[1:] |= flat
        flat_count += int(flat.sum())
    cells = feasible[:-1, :-1] & feasible[1:, :-1] & feasible[:-1, 1:] & feasible[1:, 1:]
    mixed = (loss[1:, 1:] - loss[:-1, 1:] - loss[1:, :-1] + loss[:-1, :-1]) / STEP**2
    return {"sampled_minimum_components": _groups(minima, axes), "near_best_components": _groups(near, axes),
            "near_best_span_log2": [float(np.ptp(axis[idx])) for axis, idx in zip(axes, np.where(near))]
            if near.any() else None,
            "flat_adjacent_edges": flat_count, "points_touching_flat_edges": _groups(flat_vertices, axes),
            "mixed_difference_feasible_cells": int(cells.sum()),
            "max_abs_mixed_loss_difference": float(np.max(np.abs(mixed[cells]))) if cells.any() else None}


def _resolution_flags(row: dict) -> list[str]:
    selected = row["selected_log2"]
    threshold = RESOLUTION_LIMITS["coarse_or_prefix_displacement"]
    flags = [label for label, estimate in (
        ("coarse_scan_unresolved", row["coarse_mesh_choice_log2"]),
        ("draw_prefix_unresolved", row["prefix_choice_among_arm_candidate_pool_log2"]),
    ) if estimate is None or _log2_displacement(selected, estimate) > threshold]
    if row["tolerance_displacement_log2"] > RESOLUTION_LIMITS["solver_tolerance_displacement"]:
        flags.append("solver_tolerance_sensitive")
    span = row["landscape"]["total"]["near_best_span_log2"]
    if span is None:
        flags.append("near_best_region_unresolved_on_mesh")
    elif max(span) > RESOLUTION_LIMITS["near_best_span"]:
        flags.append("wide_near_best_region")
    return flags


def _positions(nominal, z, gate: Callable) -> dict:
    rows = nominal.constraints[:, 0]
    slacks = {kind: float(rows[span].min()) for kind, span in nominal.gate_rows}
    bounds = [side for coordinate, (lo, hi), name in zip(z, BOUNDS, PROTOCOL["coordinates"])
              for side, edge in ((name + "_lower", lo), (name + "_upper", hi)) if abs(coordinate - edge) <= ACTIVE_TOL]
    active = [kind for kind, slack in slacks.items() if slack <= ACTIVE_TOL]
    lo, hi = np.asarray(BOUNDS).T
    offsets = (-GATE_PROBE_STEP, 0., GATE_PROBE_STEP)
    probes = {_key(np.clip(np.add(z, (a, b)), lo, hi)) for a in offsets for b in offsets} - {z}
    failed = [(point, gate(point)["failures"]) for point in sorted(probes)]
    failures = [{"log2": point, "failures": reasons} for point, reasons in failed if reasons]
    return {"active_nominal_gates": active, "declared_box_edges": bounds, "min_constraint_slack": slacks,
            "nearby_nominal_failure_probes": failures,
            "position": "declared_box_edge" if bounds else "gate_boundary" if active or failures else "interior"}


def search(evaluator: JointEvaluator, anchors: dict) -> dict:
    """Map the declared box, then refine multiple starts for each primary loss."""
    from scipy.ndimage import label
    from scipy.stats import qmc

    mesh_started = time.perf_counter()
    axes = tuple(np.linspace(lo, hi, round((hi - lo) / STEP) + 1) for lo, hi in BOUNDS)
    samples, mesh_gates, native_failures = {}, {}, {}

    def sample(z):
        if z not in samples:
            point = evaluator(z)
            samples[z] = _all_components(point)[..., 0]
            mesh_gates[z] = point.nominal.gate
        return samples[z]

    def gate(z):
        if z not in mesh_gates:
            mesh_gates[z] = evaluator(z, nominal_only=True).gate
        return mesh_gates[z]

    def feasible(z):
        return not gate(z)["failures"]

    def native_feasible(z):
        if z not in native_failures:
            native_failures[z] = evaluator.native_gate(z)
        return not native_failures[z]

    shape = tuple(len(axis) for axis in axes)
    mesh = np.empty((*shape, *sample(BASE_POINT).shape))
    feasible_mask = np.empty(shape, dtype=bool)
    mesh_points = {}
    for i, a in enumerate(axes[0]):
        for j, b in enumerate(axes[1]):
            z = _key((a, b))
            mesh_points[i, j] = z
            mesh[i, j] = sample(z)
            feasible_mask[i, j] = feasible(z)
    require(set(anchors) == set(stage1.ARMS)
            and all(feasible(z) and native_feasible(z) for z in set(anchors.values())), "joint_stage1_anchor_infeasible")
    boundaries = []
    for (i, j), left in mesh_points.items():
        for neighbor in ((i + 1, j), (i, j + 1)):
            if neighbor in mesh_points:
                right = mesh_points[neighbor]
                if feasible(left) != feasible(right):
                    passed, failed = (left, right) if feasible(left) else (right, left)
                    passed, failed = _passing_end(passed, failed, feasible)
                    sample(passed)
                    boundaries.append({"passing_log2": passed, "failing_log2": failed, "passing_nominal": gate(passed),
                                       "failing_gates": gate(failed)["failures"]})
    lower, upper = np.asarray(BOUNDS).T
    explorer = qmc.Sobol(d=2, seed=SOBOL_SEED)
    sobol = [_key(z) for z in qmc.scale(explorer.random_base2(SOBOL_POWER), lower, upper)]
    for z in [*sobol, *sorted(set(anchors.values()))]:
        sample(z)
    globally_feasible = [z for z in samples if feasible(z)]
    labels, component_count = label(feasible_mask)
    components = [[mesh_points[index] for index in zip(*np.where(labels == group))]
                  for group in range(1, component_count + 1)]
    mesh_seconds = time.perf_counter() - mesh_started
    reports = {}
    for index, arm in enumerate(stage1.ARMS):
        started = time.perf_counter()
        before = evaluator.calls.copy()
        anchor = anchors[arm]
        loss = lambda z, prefix=0: float(sample(z)[index, 0, prefix, -1])
        ranked = sorted(globally_feasible, key=lambda x: (loss(x), x))
        component_leaders = sorted((min(points, key=lambda x: (loss(x), x)) for points in components),
                                   key=lambda x: (loss(x), x))
        minima = _sample_minima(mesh[:, :, index, 0, 0, -1], feasible_mask)
        minima_labels, minima_count = label(minima)
        basin_leaders = [min((mesh_points[row] for row in zip(*np.where(minima_labels == k))),
                             key=lambda x: (loss(x), x)) for k in range(1, minima_count + 1)]
        basin_leaders.sort(key=lambda x: (loss(x), x))
        seeds = [anchor]
        for z in [*component_leaders, *basin_leaders, *ranked]:
            if all(np.linalg.norm(np.subtract(z, old)) >= .5 for old in seeds):
                seeds.append(z)
            if len(seeds) == STARTS:
                break
        refined = [_refine(evaluator, arm, seed, REFINE_TOLS[0], feasible) for seed in seeds]
        first_best = min([anchor, *ranked[:1], *(z for z, _ in refined)], key=lambda x: (loss(x), x))
        tighter = _refine(evaluator, arm, first_best, REFINE_TOLS[1], feasible)
        pool = sorted(set(ranked + [z for z, _ in refined + [tighter]]), key=lambda x: (loss(x), x))
        best = next(z for z in pool if native_feasible(z))
        chosen = anchor if loss(anchor) <= loss(best) + a2.PROTOCOL["numerical_tie_tolerance"] else best
        coarse = sorted((z for (i, j), z in mesh_points.items() if i % 2 == j % 2 == 0 and feasible(z)),
                        key=lambda x: (loss(x), x))
        coarse_choice = next((z for z in coarse if native_feasible(z)), None)
        prefix_ranked = sorted(pool, key=lambda x: (loss(x, 1), x))
        prefix_choice = next(z for z in prefix_ranked if native_feasible(z))
        details = evaluator(chosen, differentiated=True, arm=arm)
        reports[arm] = {
            "selected_log2": chosen, "weights": (BASE_WEIGHTS * np.exp2(chosen)).tolist(),
            "stage1_log2": anchor, "training_loss": loss(chosen), "training_stage1_loss": loss(anchor),
            "training_improvement_over_stage1": loss(anchor) - loss(chosen),
            "coarse_mesh_choice_log2": coarse_choice,
            "sampled_global_choice_log2": ranked[0], "mesh_component_leaders_log2": component_leaders,
            "mesh_basin_leaders": [{"log2": z, "loss": loss(z)} for z in basin_leaders],
            "prefix_choice_among_arm_candidate_pool_log2": prefix_choice,
            "local_runs": [{**run, "admissible_loss": loss(z), "nominal": gate(z)} for z, run in refined],
            "tighter_run": {**tighter[1], "admissible_loss": loss(tighter[0]), "nominal": gate(tighter[0])},
            "tolerance_displacement_log2": _log2_displacement(tighter[0], first_best),
            "tolerance_loss_difference": loss(tighter[0]) - loss(first_best),
            "nominal": details.nominal.gate, **_positions(details.nominal, chosen, gate),
            "loss_gradient_log2": details.metrics(arm, COUNTS[0])[-1, 1:].tolist(),
            "seconds": time.perf_counter() - started,
            "evaluations": {key: value - before[key] for key, value in evaluator.calls.items()},
        }
    for i, arm in enumerate(stage1.ARMS):
        row = reports[arm]
        row["landscape"] = {
            name: _landscape_diagnostics(mesh[:, :, i, j, 0, -1], feasible_mask, axes,
                min(float(v[i, j, 0, -1]) for z, v in samples.items() if feasible(z)))
            for j, name in enumerate(stage1.RESPONSE_NAMES)
        }
        row["resolution_flags"] = _resolution_flags(row)
    mesh_keys = set(mesh_points.values())
    return {
        "axes_log2": [axis.tolist() for axis in axes], "mesh_components": mesh.tolist(),
        "mesh_feasible": feasible_mask.tolist(), "mesh_nominal": [[gate(mesh_points[i, j])
            for j in range(shape[1])] for i in range(shape[0])],
        "feasible_components": _groups(feasible_mask, axes), "observed_feasible_transitions": boundaries,
        "off_mesh_points": [{"log2": z, "components": values.tolist(), "nominal": gate(z)}
                            for z, values in sorted(samples.items()) if z not in mesh_keys],
        "native_rejections": [{"log2": z, "failures": failed} for z, failed in native_failures.items() if failed],
        "choices": reports, "global_exploration_seconds": mesh_seconds, "evaluation_counts": evaluator.calls,
    }


def _comparison(target: np.ndarray, reference: np.ndarray) -> dict:
    """Compare losses on paired trajectories from the fixed fresh bank."""
    delta = target - reference
    mean_delta = float(delta.mean())
    mc_se = float(delta.std(ddof=1) / np.sqrt(len(delta))) if len(delta) > 1 else 0.
    baseline = float(reference.mean())
    margin = stage1.PRACTICAL_BAND * baseline
    low, high = mean_delta - 2 * mc_se, mean_delta + 2 * mc_se
    band = ("lower_beyond_band" if high < -margin else "higher_beyond_band" if low > margin
            else "inside_band" if -margin <= low <= high <= margin else "unresolved")
    return {"reference_loss": baseline, "loss": float(target.mean()), "loss_difference": mean_delta,
            "paired_mc_standard_error": mc_se, "descriptive_relative_band": stage1.PRACTICAL_BAND,
            "two_mc_se_band_comparison": band}


def score_frozen(evaluator: JointEvaluator, choices: dict, anchors: dict) -> dict:
    """Compare fixed policies with Stage 1 and with the empirical-window selector."""
    @lru_cache(maxsize=None)
    def point(z):
        result = evaluator(z)
        require(result.nominal.feasible and not evaluator.native_gate(z), "joint_frozen_policy_infeasible")
        return result

    empirical = _key(choices["empirical_windows"]["selected_log2"])
    scored = {}
    for arm in stage1.ARMS:
        joint, stage1_z = _key(choices[arm]["selected_log2"]), anchors[arm]
        target, baseline = point(joint), point(stage1_z)
        count = COUNTS[0]
        scored[arm] = {
            "joint_log2": joint, "stage1_log2": stage1_z,
            "joint_weights": (BASE_WEIGHTS * np.exp2(joint)).tolist(),
            "stage1_weights": (BASE_WEIGHTS * np.exp2(stage1_z)).tolist(),
            "identical_to_stage1": joint == stage1_z, "identical_to_window_selected_policy": joint == empirical,
            "own_metric_means_joint": target.metrics(arm, count)[:, 0].tolist(),
            "own_metric_means_stage1": baseline.metrics(arm, count)[:, 0].tolist(),
            "window_metric_means_joint": target.metrics("empirical_windows", count)[:, 0].tolist(),
            "window_metric_means_stage1": baseline.metrics("empirical_windows", count)[:, 0].tolist(),
            "own_law_joint_minus_stage1": _comparison(target.samples(arm)[:, -1, 0],
                                                    baseline.samples(arm)[:, -1, 0]),
            "window_law_joint_minus_stage1": _comparison(target.samples("empirical_windows")[:, -1, 0],
                                                       baseline.samples("empirical_windows")[:, -1, 0]),
            "window_law_joint_minus_window_selection": _comparison(target.samples("empirical_windows")[:, -1, 0],
                                                                  point(empirical).samples("empirical_windows")[:, -1, 0]),
            **{name: choices[arm][name] for name in ("position", "active_nominal_gates", "declared_box_edges",
                                                    "nearby_nominal_failure_probes", "resolution_flags")},
        }
    return scored
