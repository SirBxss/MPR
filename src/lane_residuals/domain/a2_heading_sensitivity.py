"""Screen one heading-cost axis using unchanged recovery loss and synthetic laws."""

from dataclasses import replace

import numpy as np

from . import a2_budget_pilot as pilot, a2_rate_design as rate, planner_parameter_selection as a2
from .artifact_registry import require
from .reference_planner import ReferencePlannerConfig

REVISION = "a2-heading-sensitivity-v1"
BALANCE_FRACTIONS = (.125, .25, .5, 1., 2.)
BASELINE = 0
PROTOCOL = {
    "a2_revision": a2.REVISION,
    "heading_weight_axis": "baseline_then_fractions_of_equal_cost_at_a2_lateral_and_heading_normalizers",
    "heading_balance_fractions": list(BALANCE_FRACTIONS),
    "other_planner_weights": "frozen_pr65_common_frontier_configuration",
    "tasks": a2.TASKS.tolist(),
    "loss": a2.PROTOCOL["loss"],
    "nominal_tracking_anchor": "best_of_original_nine_curvature_settings_on_pr64_common_contexts_per_outing",
    "nominal_tracking_allowance": rate.PROTOCOL["tracking_allowance"],
    "nominal_probe_tracking_fraction": rate.PROTOCOL["passive_probe_tracking_fraction"],
    "nominal_peak_limits": rate.PROTOCOL["nominal_peak_limits"],
    "synthetic_rms_m": rate.PROTOCOL["synthetic_sigmas_m"],
    "synthetic_frame_correlations": rate.PROTOCOL["synthetic_rhos"],
    "synthetic_spatial_length_m": rate.PROTOCOL["spatial_length_m"],
    "synthetic_loss": "equal_outing_and_within_outing_context_means_of_nominal_loss_plus_covariance_trace",
    "descriptive_relative_band": rate.PROTOCOL["relative_margin"],
    "criterion": "baseline_feasible_and_equal_rms_disjoint_bands_with_at_least_one_interior_choice",
}
UPPER_REVISION = "a2-heading-upper-closure-v1"
UPPER_PROTOCOL = {
    **PROTOCOL,
    "heading_balance_fractions": [*BALANCE_FRACTIONS, 4.],
    "nominal_only_boundary_balance_fraction": 8.,
    "boundary_rule": "next_doubling_fails_existing_passive_recovery_gate",
}


def _contrasts(probes: list[dict], feasible: list[int]) -> list[dict]:
    """Isolate temporal correlation by holding synthetic RMS and spatial law fixed."""
    keyed = {(row["sigma_m"], row["rho"]): row for row in probes}
    admissible = set(feasible)
    contrasts = []
    for rms in PROTOCOL["synthetic_rms_m"]:
        weak, strong = (keyed[rms, rho] for rho in PROTOCOL["synthetic_frame_correlations"])
        common = sorted(set(weak["near_optimal_candidates"]) & set(strong["near_optimal_candidates"]))
        interior = [row["choice"] for row in (weak, strong)
                    if {row["choice"] - 1, row["choice"] + 1} <= admissible]
        contrasts.append({
            "rms_m": rms, "choices_in_correlation_order": [weak["choice"], strong["choice"]],
            "common_within_band_candidates": common, "choices_with_two_feasible_neighbors": interior,
            "passes": not common and bool(interior),
        })
    return contrasts


def diagnose(panel: pilot.Panel, covariates: dict[str, np.ndarray], baseline: ReferencePlannerConfig,
             *, extend_upper: bool = False) -> dict:
    """Compare heading settings on pinned covariates and fixed synthetic second moments."""
    units = a2.PROTOCOL["normalization"]
    equal_cost = baseline.weight_lateral * (units["lateral_m"] / units["heading_rad"]) ** 2
    require(baseline.weight_heading < equal_cost * BALANCE_FRACTIONS[0], "heading_screen_baseline_grid_order")
    fractions = UPPER_PROTOCOL["heading_balance_fractions"] if extend_upper else BALANCE_FRACTIONS
    configs = (baseline, *(replace(baseline, weight_heading=equal_cost * factor) for factor in fractions))
    _, anchor, _ = pilot.nominal_curvature_grid(panel, covariates)
    groups, group_index, contexts, original_best, tracking_limit = rate._nominal_inputs(panel, covariates, anchor)
    candidates = list(rate._candidate_reports(groups, group_index, contexts, tracking_limit, configs, range(len(configs))))
    for row, config in zip(candidates, configs):
        row.update(heading_weight=config.weight_heading, heading_balance_fraction=config.weight_heading / equal_cost)
    feasible = [row["candidate"] for row in candidates if not row["nominal_gate_failures"]]
    macro = np.asarray([row["macro_components"] for row in candidates])
    weights = np.array([1 / (len(groups) * np.count_nonzero(group_index == index)) for index in group_index])
    probes = rate._synthetic_losses(contexts, weights, feasible, macro, configs, default=BASELINE) if feasible else []
    contrasts = _contrasts(probes, feasible) if probes else []
    reasons = []
    if BASELINE not in feasible:
        reasons.append("frozen_baseline_fails_common_panel_nominal_gates")
    if len(feasible) < 2:
        reasons.append("fewer_than_two_feasible_heading_weights")
    elif not any(row["passes"] for row in contrasts):
        reasons.append("no_equal_rms_temporal_contrast_with_disjoint_bands_and_interior_choice")
    result = {
        "component_order": list(a2.COMPONENTS), "context_count": len(contexts), "equal_cost_heading_weight": equal_cost,
        "nominal_anchor": {"outing_ids": groups, "grid_best_tracking": original_best.tolist(),
                           "tracking_limit": tracking_limit.tolist()},
        "candidates": candidates, "feasible_candidates": feasible,
        "nominal_choice": rate._loss_summary(macro[:, -1], feasible, default=BASELINE) if feasible else None,
        "synthetic_covariance_probes": probes, "equal_rms_temporal_contrasts": contrasts, "stop_reasons": reasons,
    }
    if extend_upper:
        factor = UPPER_PROTOCOL["nominal_only_boundary_balance_fraction"]
        boundary_config = replace(baseline, weight_heading=equal_cost * factor)
        boundary, = rate._candidate_reports(groups, group_index, contexts, tracking_limit,
                                            (*configs, boundary_config), (len(configs),))
        boundary.update(heading_weight=boundary_config.weight_heading, heading_balance_fraction=factor)
        result["nominal_only_boundary"] = boundary
        if "passive_probe_recovery_failed" not in boundary["nominal_gate_failures"]:
            reasons.append("next_doubling_did_not_fail_passive_recovery_gate")
    return result
