"""Score the frozen steering-rate grid and summarize matched development contrasts."""

from statistics import mean, median

import numpy as np

from . import a2_budget_pilot as pilot, a2_rate_design as rate, planner_parameter_selection as a2
from .artifact_registry import require

REVISION = "a2-repeated-rate-budget-study-v1"
CONFIGS = rate.CONFIGS + rate.UPPER_CONFIGS
MARGIN = pilot.PROTOCOL["descriptive_margin"]
PROTOCOL = {
    "a2_revision": a2.REVISION,
    "budgets": list(pilot.BUDGETS), "arms": list(pilot.ARMS),
    "draws": pilot.DRAWS, "prefix_draws": pilot.PREFIX, "seed": pilot.SEED,
    "planner_loss": a2.PROTOCOL["loss"], "tasks": a2.TASKS.tolist(),
    "selection": "same_draws_across_rates_equal_tasks_draws_and_contexts_within_outing_then_equal_outings",
    "tie_rule": "a2_numerical_tolerance_with_default_rate_first_then_ascending_index",
    "training": "train_each_method_on_assigned_whole_outings_common_query_covariates_and_no_audit_inputs",
    "audit": "sealed_selected_rates_only_on_previously_consulted_inner_development_sequences",
    "audit_reference": "five_outing_empirical_selected_rate",
    "audit_nominal_gate": "original_nine_curvature_settings_on_same_audit_sequences_plus_a2_peak_limits",
    "descriptive_relative_band": MARGIN,
    "fit_failure": "seal_all_attempts_and_score_successful_choices_report_missing_pairs",
}


def _choose(losses: np.ndarray, candidates: list[int]) -> int:
    best = losses.min()
    tied = [i for i, loss in zip(candidates, losses)
            if loss <= best + a2.PROTOCOL["numerical_tie_tolerance"]]
    return rate.DEFAULT if rate.DEFAULT in tied else tied[0]


def selection_score(profiles: np.ndarray, panel: pilot.Panel, conditions: np.ndarray,
                    offsets: np.ndarray, candidates: list[int]) -> dict:
    """Compare rate weights using the same realized draws in a method/subset."""
    require(profiles.shape == (pilot.DRAWS, len(conditions), 21) and np.isfinite(profiles).all(),
            "budget_study_finite_selection_profiles")
    metrics = np.empty((2, len(candidates), len(panel.contexts), len(a2.COMPONENTS)))
    for row, candidate in enumerate(candidates):
        for index, context in enumerate(panel.contexts):
            lo, hi = offsets[index:index + 2]
            values = a2.rollout_costs_for_config(profiles[:, lo:hi], conditions[lo:hi, 0],
                                                  context.intervals(), CONFIGS[candidate], a2.TASKS)
            for branch, count in enumerate((pilot.DRAWS, pilot.PREFIX)):
                metrics[branch, row, index] = [values[key][:count].mean() for key in a2.COMPONENTS]
    groups = np.array([context.outing for context in panel.contexts])
    full, prefix = np.mean([metrics[:, :, groups == oid].mean(axis=2) for oid in sorted(set(groups))], axis=0)
    chosen = _choose(full[:, -1], candidates)
    prefix_choice = _choose(prefix[:, -1], candidates)
    selected_row = candidates.index(chosen)
    return {
        "status": "selected", "candidate": chosen, "prefix_candidate": prefix_choice,
        "prefix_agrees": chosen == prefix_choice, "upper_frontier": chosen == candidates[-1],
        "component_order": list(a2.COMPONENTS), "candidate_macro_components": full.tolist(),
        "prefix_candidate_macro_components": prefix.tolist(),
        "runner_up_loss_gap": min(row[-1] for index, row in enumerate(full) if index != selected_row)
        - full[selected_row, -1],
    }


def realized_replay(mask: np.ndarray, panel: pilot.Panel, expected: dict) -> dict:
    """Count exact identities before any loss is computed and check deterministic cases."""
    counts = mask.sum(axis=1).tolist()
    probabilities = [p["value"] for p in expected["per_context_probability"]]
    require(len(counts) == len(probabilities)
            and all((p != 0 or n == 0) and (p != 1 or n == pilot.DRAWS) for n, p in zip(counts, probabilities)),
            "budget_study_deterministic_replay_mismatch")
    by_outing = {outing: mean(n / pilot.DRAWS for ctx, n in zip(panel.contexts, counts) if ctx.outing == outing)
                 for outing in sorted({ctx.outing for ctx in panel.contexts})}
    return {
        "exact_draws_by_context": counts, "exact_draws_total": sum(counts), "macro_probability_realized": mean(by_outing.values()),
        "macro_probability_expected": expected["macro_probability"]["value"],
        "certain_context_indices": expected["certain_context_indices"],
    }


def audit_grid(residuals: np.ndarray, speeds: np.ndarray, sequences: list[pilot.Sequence],
               selected_candidates: list[int]) -> dict:
    """Evaluate only frozen rate choices on observed residuals, with separate zero-error gates."""
    def nominal(config):
        return [rate.nominal_summary(speeds[s.start:s.stop], s.intervals(), config) for s in sequences]

    anchor = min(np.mean([row[0][0] for row in nominal(a2.config(i))]) for i in range(len(a2.CANDIDATES)))
    limit = float((1 + pilot.PROTOCOL["nominal_gate"]) * anchor)
    results = {}
    for candidate in selected_candidates:
        records = []
        nominal_rows = nominal(CONFIGS[candidate])
        for seq in sequences:
            lo, hi = seq.start, seq.stop
            costs = a2.rollout_costs_for_config(residuals[None, lo:hi], speeds[lo:hi], seq.intervals(),
                                                 CONFIGS[candidate], a2.TASKS)
            records.append({"sequence_index": seq.index, "metrics": {key: float(costs[key].mean()) for key in a2.METRICS}})
        tracking = float(np.mean([row[0][0] for row in nominal_rows]))
        violating = sum(bool(np.any(row[2] > pilot.NOMINAL_PEAK_LIMIT)) for row in nominal_rows)
        results[str(candidate)] = {
            "observed": {key: mean(row["metrics"][key] for row in records) for key in a2.METRICS},
            "sequence_scores": records, "nominal_mean_tracking": tracking,
            "nominal_tracking_limit": limit, "nominal_envelope_violating_sequences": violating,
            "nominal_passes": tracking <= limit + 1e-12 and violating == 0,
        }
    return results


def compare(subsets: list[dict], grid: dict) -> dict:
    """Describe paired contrasts at equal budgets and versus the common full-budget baseline."""
    full, = [row for row in subsets if row["budget"] == pilot.BUDGETS[-1]]
    reference = grid[str(full["choices"]["empirical"]["candidate"])]
    reference_loss = reference["observed"]["loss"]
    comparisons = []
    for subset in subsets:
        methods = {}
        for method, choice in subset["choices"].items():
            if choice["status"] != "selected":
                methods[method] = {"status": choice["status"]}
                continue
            outcome = grid[str(choice["candidate"])]
            loss = outcome["observed"]["loss"]
            methods[method] = {
                "status": "scored", "candidate": choice["candidate"], "audit_loss": loss,
                "loss_minus_five_outing_empirical": loss - reference_loss,
                "within_two_percent_of_five_outing_empirical": loss <= reference_loss * (1 + MARGIN),
                "nominal_passes": outcome["nominal_passes"], "prefix_agrees": choice["prefix_agrees"],
            }
        ar, emp = methods["one_state_ar"], methods["empirical"]
        paired = ar["status"] == emp["status"] == "scored"
        comparisons.append({
            "subset_index": subset["subset_index"], "budget": subset["budget"], "methods": methods,
            "calibration_frames": subset["calibration_frames"],
            "ar_minus_equal_budget_empirical": ar["audit_loss"] - emp["audit_loss"] if paired else None,
            "same_candidate": ar["candidate"] == emp["candidate"] if paired else None,
        })
    by_budget = {}
    for budget in pilot.BUDGETS:
        rows = [row for row in comparisons if row["budget"] == budget]
        deltas = [row["ar_minus_equal_budget_empirical"] for row in rows
                  if row["ar_minus_equal_budget_empirical"] is not None]
        by_budget[str(budget)] = {
            "attempted_pairs": len(rows), "scored_pairs": len(deltas),
            "calibration_frame_range": [min(row["calibration_frames"] for row in rows),
                                        max(row["calibration_frames"] for row in rows)],
            "matched_choices": sum(row["same_candidate"] is True for row in rows),
            "paired_loss_delta_min_median_max": [min(deltas), median(deltas), max(deltas)] if deltas else None,
            "methods": {arm: {
                "scored": sum(item["status"] == "scored" for item in (row["methods"][arm] for row in rows)),
                "prefix_agreements": sum(row["methods"][arm].get("prefix_agrees", False) for row in rows),
                "within_reference_band_and_nominal": sum(
                    reference["nominal_passes"] and row["methods"][arm].get("nominal_passes", False)
                    and row["methods"][arm]["within_two_percent_of_five_outing_empirical"] for row in rows),
            } for arm in pilot.ARMS},
        }
    full_comparison, = [row for row in comparisons if row["budget"] == pilot.BUDGETS[-1]]
    return {"reference_five_outing_empirical_loss": reference_loss, "reference_nominal_passes": reference["nominal_passes"],
            "full_budget_same_candidate": full_comparison["same_candidate"], "by_budget": by_budget,
            "subset_comparisons": comparisons}
