"""Matched residual-law controls and common-bank policy scores for a2."""

from dataclasses import replace

import numpy as np

from . import a2_continuous_rate as rate, a2_joint_weights as joint, planner_parameter_selection as a2
from .a2_joint_dynamics import BASE_WEIGHTS
from .artifact_registry import require
from .temporal_planner_pilot import permute_draws

REVISION = "a2-matched-model-roster-v1"
SCOPE = rate.SCOPE
REFERENCE = "empirical_windows"
FIXED = "fixed_reference_controller"
EVALUATION_SEED = 193407
DRAWS, PREFIX = joint.COUNTS
EXTRA_ARMS = ("diagonal_gaussian", "frozen_cap_ar", "stationary_ar_permuted", "one_state_ar_permuted",
              "frozen_cap_ar_time_shuffled", "empirical_windows_shuffled")
SELECTORS = (*rate.ARMS, *EXTRA_ARMS)
ROSTER = (*SELECTORS, FIXED, "two_state_aiohmm", "three_state_aiohmm")
PROTOCOL = {
    "revision": REVISION,
    "scope": SCOPE,
    "roster": list(ROSTER),
    "selectors": list(SELECTORS),
    "fixed_reference_policy": list(joint.BASE_POINT),
    "candidate_design": "matched_budget_nominal_mesh_boundary_and_sobol_on_exact_stage2_panel",
    "objective": "fixed_a2_total_loss_preserving_stage1_nominal_gates",
    "selection_seed": joint.PROTOCOL["selection_seed"],
    "evaluation_seed": EVALUATION_SEED,
    "evaluation_law": REFERENCE,
    "draws": DRAWS,
    "prefix": PREFIX,
    "framewise_permutations": "per_noninitial_frame_between_draws_within_each_half",
    "frozen_cap_time_shuffle": "within_each_draw_and_sequence_including_reset_frame",
    "diagonal_gaussian": "accepted_unconditional_mean_and_marginal_variances_independent_stations",
    "reported_uncertainty_unit": "paired_monte_carlo_draw_on_fixed_development_panel",
}


def roster(admission: dict) -> dict[str, dict]:
    """Keep every registered arm and its explicit status in the result."""
    require(admission["frozen_cap_ar"]["status"] == "eligible"
            and admission["two_state_aiohmm"]["status"] == "ineligible", "model_roster_unexpected_pr77_admission")
    entries = {name: {"status": "selector"} for name in SELECTORS}
    entries["frozen_cap_ar"]["qualification"] = admission["frozen_cap_ar"]
    entries["frozen_cap_ar_time_shuffled"]["source_arm"] = "frozen_cap_ar"
    entries[FIXED] = {"status": "fixed_policy", "coordinates": list(joint.BASE_POINT)}
    entries["two_state_aiohmm"] = {"status": "ineligible", "qualification": admission["two_state_aiohmm"]}
    entries["three_state_aiohmm"] = {"status": "unsupported", "reason": "historical_fit_without_matched_qualification"}
    return entries


def _permuted_halves(draws: np.ndarray, offsets: np.ndarray, seed: int) -> np.ndarray:
    # Preserve the framewise empirical measures for both the full and prefix comparisons.
    return np.concatenate((permute_draws(draws[:PREFIX], offsets, seed),
                           permute_draws(draws[PREFIX:], offsets, seed + 1)))


def _shuffle_frames(draws: np.ndarray, offsets: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    result = np.empty_like(draws)
    for sample, shuffled in zip(draws, result):
        for lo, hi in zip(offsets[:-1], offsets[1:]):
            shuffled[lo:hi] = sample[lo:hi][rng.permutation(hi - lo)]
    return result


def selection_banks(legacy: dict, conditions: np.ndarray, offsets: np.ndarray, gaussian, frozen, seed: int) -> dict:
    """Add matched controls without changing the existing sampling calls or inputs."""
    require(tuple(legacy) == rate.ARMS, "model_roster_original_bank_order")
    diagonal = replace(gaussian, covariance=np.diag(np.diag(gaussian.covariance)))
    cap_draws = frozen.sample(conditions, offsets, sample_count=DRAWS, seed=seed)
    bank = {**legacy,
            "diagonal_gaussian": diagonal.sample(conditions, sample_count=DRAWS, seed=seed),
            "frozen_cap_ar": cap_draws,
            "stationary_ar_permuted": _permuted_halves(legacy["stationary_ar"], offsets, seed + 11),
            "one_state_ar_permuted": _permuted_halves(legacy["one_state_ar"], offsets, seed + 21),
            "frozen_cap_ar_time_shuffled": _shuffle_frames(cap_draws, offsets, seed + 31),
            "empirical_windows_shuffled": _permuted_halves(legacy[REFERENCE], offsets, seed + 41)}
    require(tuple(bank) == SELECTORS and not np.any(bank["zero_disturbance"]), "model_roster_bank_contract")
    return bank


def score_reference(scorer, choices: dict, reference_draws: np.ndarray, native_gate) -> dict:
    """Evaluate every selected policy on exactly the same intact-window draws."""
    require(reference_draws.shape == (DRAWS, len(scorer.conditions), 21)
            and np.isfinite(reference_draws).all(), "model_roster_reference_draw_shape")
    points = {arm: tuple(row["coordinates"]) for arm, row in choices.items()}
    points[FIXED] = joint.BASE_POINT
    require(tuple(points) == (*SELECTORS, FIXED), "model_roster_selected_policy_coverage")
    common = np.ascontiguousarray(reference_draws.transpose(1, 0, 2))
    results = {z: (scorer.draws(z, common), native_gate(z)) for z in dict.fromkeys(points.values())}
    reference = results[points[REFERENCE]][0][:, -1]
    scored = {}
    for arm, z in points.items():
        values, nominal = results[z]
        require(arm == FIXED or not nominal["failures"], "model_roster_selected_policy_no_longer_feasible")
        scored[arm] = {
            "coordinates": list(z), "weights": (BASE_WEIGHTS * np.exp2(z)).tolist(),
            "common_bank_components": dict(zip(a2.COMPONENTS, values.mean(axis=0).tolist())),
            "common_bank_minus_intact_selection": joint._comparison(values[:, -1], reference),
            "same_policy_as_intact_selection": z == points[REFERENCE],
            "native_nominal": nominal,
        }
    return scored
