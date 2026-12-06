"""Measure simulated sustained lateral deviation on unextended development windows."""

from collections import Counter
import math

import numpy as np

from . import a2_budget_pilot as pilot, a2_rate_design as rate, planner_parameter_selection as a2
from . import temporal_planner_pilot as temporal
from .artifact_registry import require
from .reference_planner import ReferencePlannerConfig

REVISION = "a2-persistent-deviation-screen-v1"
WINDOW_NS = 600_000_000
DWELL_NS = 300_000_000
FIRST_RESPONSIVE_FRAME = 2
DRAWS = 8192
SEED = 193406
ALPHA = .05
FAMILY_ERROR = .05
BUFFERS_M = tuple(a2.PROTOCOL["normalization"]["lateral_m"] * factor for factor in (.25, .5, 1., 2., 4.))
RHOS = tuple(rate.PROTOCOL["synthetic_rhos"])
SIGMAS_M = tuple(rate.PROTOCOL["synthetic_sigmas_m"])
PROTOCOL = {
    "controller": "fixed_pr65_steering_rate_and_shared_pr66_heading_choice",
    "window_ns": WINDOW_NS, "dwell_ns": DWELL_NS, "first_responsive_frame": FIRST_RESPONSIVE_FRAME,
    "initial_state": "zero_lateral_heading_and_previous_correction",
    "event": "same_sign_lateral_state_strictly_outside_symmetric_buffer_at_all_observed_epochs_for_dwell",
    "support": "within_600ms_of_first_responsive_frame_no_bridging_extrapolation_or_interpolation",
    "covariance": "original_stationary_per_frame_ar_and_exponential_spatial_kernel",
    "draws_per_context": DRAWS, "seed": SEED, "gaussian_ar_rms_m": list(SIGMAS_M),
    "frame_correlations": list(RHOS), "spatial_length_m": rate.PROTOCOL["spatial_length_m"],
    "diagnostic_buffers_m": list(BUFFERS_M), "synthetic_risk_limit": ALPHA,
    "simultaneous_monte_carlo_error_probability": FAMILY_ERROR,
    "decision": "smallest_buffer_with_event_probability_at_most_limit",
    "ready_rule": "distinct_monte_carlo_resolved_grid_choices_at_equal_rms_below_largest_probe",
    "claim_scope": "fixed_development_contexts_and_declared_synthetic_laws_only",
}


def _window(interval_ns: tuple[int, ...]) -> tuple[int, list[tuple[int, int]]]:
    """Get the shortest observed dwell window from each eligible start."""
    clock = np.cumsum((0, *interval_ns), dtype=np.int64)
    first = FIRST_RESPONSIVE_FRAME
    limit = clock[first] + WINDOW_NS
    if clock[-1] < limit:
        return 0, []
    stop = int(np.searchsorted(clock, limit, side="right"))
    spans = []
    for lo in range(first, stop):
        end = int(np.searchsorted(clock, clock[lo] + DWELL_NS))
        if end < stop:
            spans.append((lo, end + 1))
    return stop, spans


def _lateral(profiles: np.ndarray, speeds: np.ndarray, intervals: np.ndarray,
             config: ReferencePlannerConfig) -> np.ndarray:
    """Propagate incremental state only between original observed frames."""
    state = np.zeros((len(profiles), 3))
    lateral = np.empty(profiles.shape[:2])
    for row, speed in enumerate(speeds):
        lateral[:, row] = state[:, 0]
        if row < len(intervals):
            k, g = a2.control_map_for_config(config, float(speed))
            command = state @ k + profiles[:, row] @ g
            state = temporal.propagate(state, command, float(speed), float(intervals[row]))
    require(np.isfinite(lateral).all(), "persistent_deviation_nonfinite_lateral")
    return lateral


def dwell_magnitude(lateral: np.ndarray, spans: list[tuple[int, int]]) -> np.ndarray:
    """Largest symmetric buffer exceeded with constant sign throughout a dwell."""
    magnitude = np.zeros(len(lateral))
    for lo, hi in spans:
        states = lateral[:, lo:hi]
        magnitude = np.maximum(magnitude, np.maximum(states.min(axis=1), -states.max(axis=1)))
    return magnitude


def _stationary_ar(innovations: np.ndarray, rho: float) -> np.ndarray:
    profiles = innovations.copy()
    scale = math.sqrt(1 - rho ** 2)
    for frame in range(1, profiles.shape[1]):
        profiles[:, frame] = rho * profiles[:, frame - 1] + scale * innovations[:, frame]
    return profiles


def _risk_rows(probabilities: np.ndarray, epsilon: float) -> dict:
    lower = [max(0., float(p) - epsilon) for p in probabilities]
    upper = [min(1., float(p) + epsilon) for p in probabilities]
    possible = next((b for b, lo in zip(BUFFERS_M, lower) if lo <= ALPHA), None)
    certified = next((b for b, hi in zip(BUFFERS_M, upper) if hi <= ALPHA), None)
    if possible is None:
        status = "above_grid"
    elif possible == certified:
        status = "resolved"
    else:
        status = "monte_carlo_uncertain"
    return {
        "status": status, "selected_buffer_m": certified if status == "resolved" else None,
        "smallest_possible_buffer_m": possible, "smallest_certified_buffer_m": certified,
        "risk_by_buffer": [{"buffer_m": b, "probability": float(p), "mc_lower": lo, "mc_upper": hi}
                           for b, p, lo, hi in zip(BUFFERS_M, probabilities, lower, upper)],
    }


def diagnose(panel: pilot.Panel, covariates: dict[str, np.ndarray], config: ReferencePlannerConfig) -> dict:
    """Test whether temporal dependence changes a fixed synthetic buffer decision."""
    windows = []
    support = Counter()
    parent = Counter(context.outing for context in panel.contexts)
    for context in panel.contexts:
        stop, spans = _window(context.intervals_ns)
        if spans:
            support[context.outing] += 1
            windows.append((context, stop, spans))
    coverage = [{"outing_ordinal": index, "parent_contexts": parent[oid], "supported_contexts": support[oid]}
                for index, oid in enumerate(sorted(parent), start=1)]
    report = {"coverage_by_outing": coverage, "common_contexts": len(panel.contexts),
              "supported_contexts": len(windows), "probes": [], "contrasts": [], "stop_reasons": []}
    if set(support) != set(parent):
        report["stop_reasons"] = ["support_missing_from_at_least_one_common_panel_outing"]
        return report

    stations = np.asarray(a2.STATIONS_M)
    spatial = np.exp(-np.abs(stations[:, None] - stations) / PROTOCOL["spatial_length_m"])
    root = np.linalg.cholesky(spatial)
    rng = np.random.default_rng(SEED)
    risks = np.zeros((len(RHOS), len(SIGMAS_M), len(BUFFERS_M)))
    sum_squared_weights = 0.
    buffers = np.asarray(BUFFERS_M)
    for context, stop, spans in windows:
        weight = 1 / (len(parent) * support[context.outing])
        sum_squared_weights += weight ** 2
        speeds = covariates[context.outing][context.start:context.start + stop, 0]
        intervals = context.intervals()[:stop - 1]
        innovations = rng.standard_normal((DRAWS, stop, len(stations))) @ root.T
        for index, rho in enumerate(RHOS):
            profiles = _stationary_ar(innovations, rho)
            amplitude = dwell_magnitude(_lateral(profiles, speeds, intervals, config), spans)
            for column, rms in enumerate(SIGMAS_M):
                risks[index, column] += weight * np.mean(rms * amplitude[:, None] > buffers, axis=0)

    # Conditional on fixed contexts, simulated paths are independent within each
    # law/RMS. A union bound requires no independence between laws or thresholds.
    epsilon = math.sqrt(math.log(2 * risks.size / FAMILY_ERROR) * sum_squared_weights / (2 * DRAWS))
    report["simultaneous_mc_half_width"] = epsilon
    for column, rms in enumerate(SIGMAS_M):
        pair = [{"rho": rho, "rms_m": rms, **_risk_rows(risks[row, column], epsilon)}
                for row, rho in enumerate(RHOS)]
        report["probes"].extend(pair)
        resolved = all(row["status"] == "resolved" for row in pair)
        selected = [row["selected_buffer_m"] for row in pair]
        report["contrasts"].append({
            "rms_m": rms, "buffers_m": selected, "both_resolved": resolved,
            "different_resolved_buffers": resolved and selected[0] != selected[1],
        })
    switched = [row["rms_m"] for row in report["contrasts"] if row["different_resolved_buffers"]]
    if not any(rms < max(SIGMAS_M) for rms in switched):
        report["stop_reasons"] = ["buffer_decision_differs_at_largest_probe_only" if switched
                                  else "no_distinct_resolved_buffers_at_equal_rms"]
    return report
