"""Inspect a bounded continuous rate landscape with frozen disturbance draws."""

from dataclasses import dataclass, replace
from functools import lru_cache
import math
from typing import Callable

import numpy as np

from . import a2_budget_pilot as pilot, a2_budget_study as study
from . import a2_rate_design as rate, planner_parameter_selection as a2
from .artifact_registry import require
from .reference_planner import ReferencePlannerConfig

REVISION = "a2-continuous-rate-v2"
SCOPE = "development_training_contexts_simulated_draws"
ARMS = (*a2.ARMS, "empirical_windows")
GRID = tuple(float(cfg.weight_curvature_rate) for cfg in study.CONFIGS[:8])
LOW, HIGH = math.log2(GRID[0]), math.log2(GRID[-1])
DEFAULT = math.log2(GRID[rate.DEFAULT])
FINE_STEPS = 128
COARSE_STEP = (HIGH - LOW) / (FINE_STEPS // 2)
LOG_RESOLUTION = 1e-5
FLAT_SLOPE = .001
PRACTICAL_BAND = .02
NEAR_BEST_SPAN_LIMIT = 1.
EVALUATION_SEED = 193403
RESPONSE_NAMES = ("total", "paired")
PROTOCOL = {
    "revision": REVISION,
    "matched_discrete_rate_grid": list(GRID),
    "log2_rate_bounds": [LOW, HIGH],
    "scan_intervals": [FINE_STEPS // 2, FINE_STEPS],
    "refinement_log2_tolerance": LOG_RESOLUTION,
    "flat_relative_loss_per_octave": FLAT_SLOPE,
    "near_best_relative_margin": PRACTICAL_BAND,
    "resolution_limits_log2": {"coarse_or_prefix_displacement": COARSE_STEP,
                               "near_best_span": NEAR_BEST_SPAN_LIMIT},
    "arms": list(ARMS),
    "selection_seed": a2.PROTOCOL["seed"],
    "evaluation_seed": EVALUATION_SEED,
    "draws": a2.PROTOCOL["draws"],
    "prefix_draws": a2.PROTOCOL["prefix_draws"],
    "primary_response": "total",
    "metrics": list(a2.COMPONENTS),
    "outer_score": a2.PROTOCOL["loss"],
    "nominal_gate": "original_pr58_effort_grid_best_per_training_outing",
    "ties": "default_then_lower_weight_within_a2_absolute_tolerance",
}


@dataclass(frozen=True)
class RatePoint:
    """Fixed-bank scores indexed by response, draw and metric for each sampler."""

    gate: dict
    draw_scores: dict[str, np.ndarray]

    @property
    def feasible(self) -> bool:
        return not self.gate["failures"]

    def loss(self, arm: str, response: int = 0, count: int | None = None) -> float:
        return float(self.draw_scores[arm][response, :count, -1].mean())


@lru_cache(maxsize=1)
def _probes():
    spec = a2.PROTOCOL["nominal_probes"]
    return tuple((np.full(spec["frames"], speed), np.full(spec["frames"] - 1, spec["dt_s"]))
                 for speed in spec["speeds_mps"])


def frozen_evaluator(draws: dict[str, np.ndarray], speeds: np.ndarray,
                     contexts: list[dict], tracking_anchor: list[float]) -> Callable[[float], RatePoint]:
    """Reuse the a2 rollout and nominal gates for any positive rate in the bracket."""
    native = native_config_evaluator(draws, speeds, contexts, tracking_anchor)

    @lru_cache(maxsize=None)
    def evaluate(log_weight: float) -> RatePoint:
        require(math.isfinite(log_weight) and LOW <= log_weight <= HIGH,
                "continuous_rate_outside_declared_range")
        return native(replace(a2.BASE, weight_curvature_rate=2.0 ** log_weight))

    return evaluate


def native_config_evaluator(
    draws: dict[str, np.ndarray], speeds: np.ndarray, contexts: list[dict], tracking_anchor: list[float],
) -> Callable[[ReferencePlannerConfig], RatePoint]:
    """Score the fixed a2 draw bank with the native rollout at a given configuration."""
    sizes = [1] + [PROTOCOL["draws"]] * (len(ARMS) - 1)
    require(tuple(draws) == ARMS and all(
        values.shape == (count, len(speeds), 21) and np.isfinite(values).all()
        for values, count in zip(draws.values(), sizes)
    ) and not np.any(draws[ARMS[0]]), "continuous_rate_fixed_ensemble_shape")
    bounds = np.cumsum([0, *sizes])
    joined = np.concatenate(tuple(draws.values()))
    tasks = np.vstack([a2.TASKS, np.zeros(3)])
    outing_ids = np.array([row["outing_id"] for row in contexts])
    groups = sorted(set(outing_ids))
    require(bool(groups), "continuous_rate_empty_panel")
    group_masks = [outing_ids == group for group in groups]
    weights = np.array([1 / (len(groups) * sum(outing_ids == oid)) for oid in outing_ids])
    anchor = np.asarray(tracking_anchor, dtype=float)
    require(anchor.shape == (len(groups),) and np.isfinite(anchor).all() and (anchor >= 0).all(),
            "continuous_rate_nominal_anchor")
    tracking_limit = anchor * (1 + rate.PROTOCOL["tracking_allowance"])
    panels = []
    end = 0
    for context in contexts:
        lo, hi = context["start_row"], context["stop_row"]
        intervals = np.asarray(context["interval_ns"]) / 1e9
        require(lo == end and 3 <= hi - lo <= rate.PROTOCOL["maximum_frames"] and hi <= len(speeds)
                and len(intervals) == hi - lo - 1, "continuous_rate_context_partition")
        panels.append((joined[:, lo:hi], speeds[lo:hi], intervals))
        end = hi
    require(end == len(speeds), "continuous_rate_context_coverage")

    def evaluate(config: ReferencePlannerConfig) -> RatePoint:
        macro = np.zeros((2, len(joined), len(a2.COMPONENTS)))
        nominal = []
        context_peaks = []
        for weight, (profiles, velocity, intervals) in zip(weights, panels):
            result = a2.rollout_costs_for_config(profiles, velocity, intervals, config, tasks)
            total = np.stack([result[key][:, :-1].mean(axis=1) for key in a2.COMPONENTS], axis=1)
            paired = np.stack([result[key][:, -1] for key in a2.COMPONENTS], axis=1)
            require(np.allclose(total - total[:1], paired, rtol=1e-10, atol=1e-10),
                    "continuous_rate_native_quadratic_decomposition")
            macro[0] += weight * total
            macro[1] += weight * paired
            nominal.append(total[0, 0])
            context_peaks.append([result[key][0, :-1].max() for key in ("peak_acceleration", "peak_jerk")])
        probes = [rate.nominal_summary(v, dt, config) for v, dt in _probes()]
        probe_ratio = np.array([row[1] for row in probes]) / a2.passive_probes()
        tracking = np.array([np.asarray(nominal)[mask].mean() for mask in group_masks])
        peaks = np.concatenate([context_peaks, [row[2] for row in probes]])
        failures = rate._candidate_reasons(tracking, tracking_limit, probe_ratio, peaks)
        return RatePoint(
            gate={"failures": failures, "nominal_tracking_by_outing": tracking.tolist(),
                  "tracking_slack_by_outing": (tracking_limit - tracking).tolist(),
                  "passive_ratio_slack": float(rate.PROTOCOL["passive_probe_tracking_fraction"] - probe_ratio.max()),
                  "peak_slack_acceleration_jerk": (np.asarray(pilot.NOMINAL_PEAK_LIMIT) - peaks.max(axis=0)).tolist()},
            draw_scores={arm: macro[:, lo:hi] for arm, lo, hi in zip(ARMS, bounds[:-1], bounds[1:])},
        )

    return evaluate


def _runs(points: list[float], mask: list[bool]) -> list[list[float]]:
    """Return intervals as runs in the sampled order."""
    runs = []
    for index, included in enumerate(mask):
        if included and (index == 0 or not mask[index - 1]):
            runs.append([points[index], points[index]])
        elif included:
            runs[-1][1] = points[index]
    return runs


def _boundary(evaluate: Callable[[float], RatePoint], left: float, right: float) -> dict:
    left_passes = evaluate(left).feasible
    while right - left > LOG_RESOLUTION:
        middle = (left + right) / 2
        if evaluate(middle).feasible == left_passes:
            left = middle
        else:
            right = middle
    passing, failing = (left, right) if left_passes else (right, left)
    return {"passing_log2": passing, "failing_log2": failing,
            "failures": evaluate(failing).gate["failures"]}


def _minimize(evaluate: Callable[[float], float], left: float, right: float) -> float:
    """Golden-section refinement inside a sampled local basin."""
    ratio = (math.sqrt(5) - 1) / 2
    a, b = right - ratio * (right - left), left + ratio * (right - left)
    fa, fb = evaluate(a), evaluate(b)
    while right - left > LOG_RESOLUTION:
        if fa <= fb:
            right, b, fb = b, a, fa
            a = right - ratio * (right - left)
            fa = evaluate(a)
        else:
            left, a, fa = a, b, fb
            b = left + ratio * (right - left)
            fb = evaluate(b)
    return a if fa <= fb else b


def _choose(points: list[float], loss: Callable[[float], float]) -> float | None:
    if not points:
        return None
    best = min(loss(x) for x in points)
    tied = [x for x in points if loss(x) <= best + a2.PROTOCOL["numerical_tie_tolerance"]]
    return DEFAULT if DEFAULT in tied else min(tied)


def _resolution_flags(best: float | None, coarse: float | None, prefix: float | None,
                      near: list[list[float]]) -> list[str]:
    if best is None:
        return ["no_feasible_choice"]
    flags = [label for label, estimate in (("coarse_scan_unresolved", coarse), ("draw_prefix_unresolved", prefix))
             if estimate is None or abs(best - estimate) > COARSE_STEP]
    if near[-1][1] - near[0][0] > NEAR_BEST_SPAN_LIMIT:
        flags.append("wide_near_best_region")
    return flags


def inspect_landscape(evaluate: Callable[[float], RatePoint], arms: tuple[str, ...] = ARMS) -> dict:
    """Scan all of the declared bracket and refine sampled basins and gate changes."""
    evaluate = lru_cache(maxsize=None)(evaluate)
    grid = [math.log2(weight) for weight in GRID]
    uniform = np.linspace(LOW, HIGH, FINE_STEPS + 1).tolist()
    coarse = sorted(set(uniform[::2] + grid))
    fine = sorted(set(uniform + grid))
    boundaries = [_boundary(evaluate, a, b) for a, b in zip(fine, fine[1:])
                  if evaluate(a).feasible != evaluate(b).feasible]
    points = sorted(set(fine + [edge[key] for edge in boundaries for key in ("passing_log2", "failing_log2")]))
    passing = [x for x in points if evaluate(x).feasible]
    feasible_grid = [x for x in grid if evaluate(x).feasible]
    intervals = _runs(points, [evaluate(x).feasible for x in points])

    curves = {}
    local_points = set()
    for arm in arms:
        curves[arm] = {}
        for response, name in enumerate(RESPONSE_NAMES):
            def loss(x, count=None):
                return evaluate(x).loss(arm, response, count)

            def feasible_loss(x):
                return loss(x) if evaluate(x).feasible else math.inf

            basins = []
            low_points = [False] + [
                all(evaluate(x).feasible for x in (a, b, c)) and loss(b) <= min(loss(a), loss(c))
                for a, b, c in zip(points, points[1:], points[2:])
            ] + [False]
            for low, high in _runs(points, low_points):
                left, right = points[points.index(low) - 1], points[points.index(high) + 1]
                if max(loss(left), loss(right)) - loss(low) <= a2.PROTOCOL["numerical_tie_tolerance"]:
                    continue
                refined = _minimize(feasible_loss, left, right)
                best = _choose([x for x in (low, high, refined) if evaluate(x).feasible], loss)
                basins.append({"bracket_log2": [left, right], "minimum_log2": best, "minimum_loss": loss(best)})
                local_points.add(best)
            candidates = passing + [row["minimum_log2"] for row in basins]
            best = _choose(candidates, loss)
            saved = sorted(set(points + [row["minimum_log2"] for row in basins]))
            flat_slopes = []
            for left, right in zip(saved, saved[1:]):
                a, b = loss(left), loss(right)
                relative_slope = abs(b - a) / ((right - left) * max(abs(a), abs(b), 1e-12))
                flat_slopes.append(evaluate(left).feasible and evaluate(right).feasible
                                   and relative_slope <= FLAT_SLOPE)
            # Runs of true segments use the endpoints of those segments.
            flats = [[lo, saved[saved.index(hi) + 1]]
                     for lo, hi in _runs(saved[:-1], flat_slopes)]
            near = [] if best is None else _runs(saved, [
                evaluate(x).feasible and loss(x) <= (1 + PRACTICAL_BAND) * loss(best)
                + a2.PROTOCOL["numerical_tie_tolerance"] for x in saved
            ])
            coarse_best = _choose([x for x in coarse if evaluate(x).feasible], loss)
            fine_best = _choose([x for x in fine if evaluate(x).feasible], loss)
            grid_best = _choose(feasible_grid, loss)
            prefix_best = _choose(passing, lambda x: loss(x, PROTOCOL["prefix_draws"]))
            adjacent_failures = sorted({failure for edge in boundaries if best == edge["passing_log2"]
                                        for failure in edge["failures"]})
            position = None
            if best is not None:
                if best in (LOW, HIGH):
                    position = "declared_bracket_edge"
                elif adjacent_failures:
                    position = "gate_boundary"
                else:
                    position = "interior"
            curves[arm][name] = {
                "grid_log2": grid_best, "continuous_log2": best, "coarse_scan_log2": coarse_best,
                "fine_scan_log2": fine_best, "prefix_scan_log2": prefix_best,
                "continuous_loss": None if best is None else loss(best),
                "grid_loss": None if grid_best is None else loss(grid_best),
                "selected_position": position, "adjacent_gate_failures": adjacent_failures,
                "resolution_flags": _resolution_flags(best, coarse_best, prefix_best, near),
                "local_minima": basins, "feasible_near_best_log2_regions": near,
                "flat_log2_regions": flats,
            }
    rows = []
    for x in sorted(set(points) | local_points):
        point = evaluate(x)
        rows.append({"log2_weight": x, "weight": 2.0 ** x, "matched_grid_rate": x in grid,
                     "scan_point": x in fine, "feasible": point.feasible, "nominal": point.gate,
                     "scores": {arm: {name: {
                         str(count): point.draw_scores[arm][response, :count].mean(axis=0).tolist()
                         for count in (PROTOCOL["draws"], PROTOCOL["prefix_draws"])
                     } for response, name in enumerate(RESPONSE_NAMES)} for arm in arms}})
    return {"curves": curves, "points": rows, "feasible_log2_intervals": intervals,
            "feasibility_boundaries": boundaries, "bracket_edge_feasible": [evaluate(LOW).feasible, evaluate(HIGH).feasible],
            "matched_grid_available": bool(feasible_grid), "scan_has_feasible_points": bool(passing),
            "unique_rate_evaluations": evaluate.cache_info().misses}


def evaluate_frozen(landscape: dict, evaluate: Callable[[float], RatePoint]) -> dict:
    """Score only sealed primary policies on a fresh matched draw bank."""
    comparisons = {}
    for arm in ARMS:
        policy = landscape["curves"][arm]["total"]
        grid, continuous = policy["grid_log2"], policy["continuous_log2"]
        old, new = evaluate(grid), evaluate(continuous)
        require(old.feasible and new.feasible, "continuous_rate_sealed_policy_infeasible")
        delta = new.draw_scores[arm][0, :, -1] - old.draw_scores[arm][0, :, -1]
        comparisons[arm] = {
            "grid_weight": 2.0 ** grid, "continuous_weight": 2.0 ** continuous,
            "identical_policy": grid == continuous,
            "selected_position": policy["selected_position"], "resolution_flags": policy["resolution_flags"],
            "grid_metric_means": old.draw_scores[arm][0].mean(axis=0).tolist(),
            "continuous_metric_means": new.draw_scores[arm][0].mean(axis=0).tolist(),
            "continuous_minus_grid_loss": float(delta.mean()),
            "paired_monte_carlo_standard_error": float(delta.std(ddof=1) / math.sqrt(len(delta))) if len(delta) > 1 else 0.,
            "empirical_window_loss_at_grid": old.loss("empirical_windows"),
            "empirical_window_loss_at_continuous": new.loss("empirical_windows"),
        }
    return comparisons
