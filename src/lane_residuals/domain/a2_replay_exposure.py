"""Exact self-replay probabilities for the stratified a2 empirical sampler."""

from fractions import Fraction
from statistics import mean

from . import a2_budget_pilot as pilot
from . import planner_parameter_selection as a2
from .artifact_registry import require

REVISION = "a2-repeated-budget-replay-exposure-v1"
PROTOCOL = {
    "budgets": list(pilot.BUDGETS),
    "sampler": "uniform_supported_outing_then_sequence_then_compatible_start",
    "self_replay": "same_outing_and_same_start_as_the_intact_query_sequence",
    "aggregation": "equal_weight_per_context_within_outing_then_equal_weight_per_query_outing",
    "minimum_common_contexts_per_outing": a2.CONTEXTS_PER_OUTING - 1,
    "draws_for_expected_replays": pilot.DRAWS,
    "evaluation": "accepted_a2_contexts_from_previous_inner_development_audit_outing",
}


def probability(context: pilot.Sequence, donors: dict[str, list[tuple[int, ...]]],
                subset: list[str]) -> Fraction:
    """Return the per-draw probability of replaying the complete query itself."""
    eligible = [outing for outing in subset if outing in donors]
    require(bool(eligible), "replay_context_outside_common_support")
    if context.outing not in eligible:
        return Fraction(0)
    sequences = donors[context.outing]
    exact = [starts for starts in sequences if context.start in starts]
    require(len(exact) <= 1 and all(starts == (context.start,) for starts in exact),
            "replay_self_window_must_be_the_entire_original_sequence")
    if not exact:
        return Fraction(0)
    return Fraction(1, len(eligible) * len(sequences))


def _fraction(value: Fraction) -> dict:
    return {"numerator": value.numerator, "denominator": value.denominator, "value": float(value)}


def exposure(panel: pilot.Panel, subsets: list[dict]) -> list[dict]:
    """Keep per-context results and macro-average with the selector's outing weights."""
    query_outings = sorted({context.outing for context in panel.contexts})
    require(bool(query_outings) and len(panel.contexts) == len(panel.donors), "replay_common_panel_shape")
    summaries = []
    for subset in subsets:
        outings = subset["outing_ids"]
        rates = [probability(context, donors, outings) for context, donors in zip(panel.contexts, panel.donors)]
        by_outing = {
            outing: mean(rate for context, rate in zip(panel.contexts, rates) if context.outing == outing)
            for outing in query_outings
        }
        certain = sum(rate == 1 for rate in rates)
        support = subset["common_panel_self_donation"]
        require(certain == support["self_only_context_count"], "replay_self_only_support_mismatch")
        summaries.append({
            "budget": subset["budget"], "calibration_outing_ids": outings,
            "calibration_frames": subset["frames"], "calibration_sequences": subset["sequences"],
            "window_share": support["share_of_eligible_windows"],
            "per_context_probability": [_fraction(rate) for rate in rates],
            "probability_by_query_outing": {oid: _fraction(value) for oid, value in by_outing.items()},
            "macro_probability": _fraction(mean(by_outing.values())),
            "max_context_probability": _fraction(max(rates)),
            "certain_context_indices": [index for index, rate in enumerate(rates) if rate == 1],
            "expected_exact_draws_across_all_contexts": _fraction(sum(rates) * pilot.DRAWS),
        })
    return summaries
