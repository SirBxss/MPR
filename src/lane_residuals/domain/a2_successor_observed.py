"""Outcome-independent scenario selection and paired descriptive summaries."""

from statistics import fmean

from . import a2_budget_pilot as pilot, a2_matched_budget as budget, a2_model_roster as roster
from . import planner_parameter_selection as a2

PROTOCOL = {
    "revision": "a2-successor-observed-v1",
    "contexts": "existing_a2_whole_sequence_eligibility_then_deterministic_source_order_spread",
    "maximum_contexts_per_outing": a2.CONTEXTS_PER_OUTING,
    "maximum_context_frames": budget.MAX_FRAMES,
    "nominal_anchor": "minimum_original_discrete_grid_clean_tracking_mean_on_selected_contexts_per_outing",
    "nominal_rule": a2.PROTOCOL["nominal_gate"],
    "nominal_peak_limits": budget.PROTOCOL["nominal_limits"],
    "nominal_tracking_allowance": budget.PROTOCOL["nominal_tracking_allowance"],
    "loss": budget.PROTOCOL["loss"],
    "scoring": "native_four_recovery_tasks_equal_sequences_then_outings_same_policy_scored_once",
    "summary": "equal_outing_mean_range_and_leave_one_out",
    "required_observed_outings": 5,
    "missing_support": "retain_rows_and_omit_aggregate_when_any_locked_outing_or_selected_subset_is_missing",
    "inference": "descriptive",
}


def context_plan(spec, conditions):
    """Choose whole sequences and compute the clean anchor using covariates."""
    eligible = budget.scenarios(spec, conditions)
    sequences = pilot.spread(eligible, PROTOCOL["maximum_contexts_per_outing"])
    anchor = budget.observed_nominal_anchor(conditions[:, 0], sequences) if sequences else None
    return {"eligible_sequences": len(eligible), "selected_sequences": [s.record() for s in sequences],
            "nominal_tracking_anchor": anchor}, sequences


def _contrast(by_outing):
    values = list(by_outing.values())
    return {"equal_outing_mean": fmean(values), "outing_range": [min(values), max(values)],
            "leave_one_out": {oid: fmean(v for k, v in by_outing.items() if k != oid) for oid in by_outing}}


def _arm(arm, trial_rows, scores, reference, readiness):
    entries = [row["choices"][arm] for row in trial_rows]
    ids = [row["candidate"] for row in entries if row["status"] == "selected"]
    missing = [{"subset_index": trial["subset_index"], "status": row["status"]}
               for trial, row in zip(trial_rows, entries) if row["status"] != "selected"]
    if arm not in roster.SELECTORS:
        ids = [roster.FIXED] if arm == roster.FIXED else []
        missing = []
    complete_selection = bool(ids) and not missing
    records = {}
    for oid, outing in scores.items():
        policies = outing["policies"]
        rows = [policies.get(str(candidate)) for candidate in ids]
        ref = policies.get(str(reference))
        if not (complete_selection and ref is not None and all(row is not None for row in rows)):
            records[oid] = {"status": "unavailable", "relative_loss": None}
            continue
        loss = fmean(row["observed"]["loss"] for row in rows)
        reference_loss = ref["observed"]["loss"]
        failures = {str(candidate): row["nominal"]["failures"] for candidate, row in zip(ids, rows)
                    if row["nominal"]["failures"]}
        if ref["nominal"]["failures"]:
            failures[str(reference)] = ref["nominal"]["failures"]
        records[oid] = {"status": "nominal_gate_failed" if failures else "scored", "loss": loss,
                        "reference_loss": reference_loss, "relative_loss": loss / reference_loss - 1.,
                        "nominal_failures_by_policy": failures}
    paired = {oid: row["relative_loss"] for oid, row in records.items() if row["relative_loss"] is not None}
    complete_outings = len(paired) == PROTOCOL["required_observed_outings"]
    if arm not in roster.SELECTORS and arm != roster.FIXED:
        status = readiness["status"]
    elif missing:
        status = "incomplete_selector_trials"
    elif not complete_outings:
        status = "incomplete_outing_support"
    else:
        status = "nominal_gate_failed" if any(row["nominal_failures_by_policy"] for row in records.values()) else "scored"
    return {"status": status, "policy_ids": ids, "unavailable_selector_trials": missing, "outings": records,
            "descriptive": _contrast(paired) if complete_outings else None}


def summarize(trials, scores, model_roster, comparisons):
    """Report each roster row and budget with the full-window policy as the paired reference."""
    full, = [trial for trial in trials if trial["budget"] == budget.BUDGETS[-1]]
    reference = full["choices"][roster.REFERENCE]["candidate"]
    budgets = {}
    for size in budget.BUDGETS:
        subset_rows = [row for row in trials if row["budget"] == size]
        budgets[str(size)] = {arm: _arm(arm, subset_rows, scores, reference, model_roster[arm]) for arm in roster.ROSTER}

    primary = budgets[str(comparisons["primary_calibration_budget"])]
    learned, baseline = (primary[comparisons[key]] for key in ("primary_learned_arm", "same_budget_baseline"))
    evaluable = learned["status"] == baseline["status"] == "scored"
    paired = {oid: learned["outings"][oid]["relative_loss"] - baseline["outings"][oid]["relative_loss"]
              for oid in scores} if evaluable else {}
    signal = (learned["descriptive"]["equal_outing_mean"] <= budget.MARGIN
              < baseline["descriptive"]["equal_outing_mean"]) if evaluable else None
    return {"budgets": budgets, "reference_candidate": reference, "model_roster": model_roster,
            "primary": {"status": "scored" if evaluable else "unavailable",
                        "excess_loss_margin": budget.MARGIN, "descriptive_efficiency_signal": signal,
                        "paired_difference_in_relative_loss": paired, "descriptive": _contrast(paired) if evaluable else None}}
