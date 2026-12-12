"""Development-only temporal perturbations and projected quadratic moments."""

from dataclasses import replace

import numpy as np

from . import a2_matched_budget as budget, a2_rate_design as rate, planner_parameter_selection as a2
from .a2_joint_dynamics import BASE_WEIGHTS, BOUNDS, native_config
from .artifact_registry import require
from .planner_parameter_design import quadratic_map_for_config
from .temporal_planner_pilot import permute_draws

SHUFFLE_SEEDS = tuple(range(20261210, 20261218))
FLOOR_FACTORS = (.5, .75, 1., 1.25, 2.)
ANCHORS = ("empirical", "empirical_windows")
PROTOCOL = {"scope": "supplementary_fixed_development_panel",
            "shuffle": "independent_per_context_frame_permutation_across_draws_of_the_complete_profile",
            "shuffle_seeds": list(SHUFFLE_SEEDS), "projected_moment": "uncentred_time_diagonal_mean_cross_and_covariance_cross",
            "stage2_anchor_arms": list(ANCHORS), "boundary": "fixed_stage2_window_effort_rate_floor_slice",
            "rate_floor_factors": list(FLOOR_FACTORS)}


def projected_terms(kernel: np.ndarray, profiles: np.ndarray) -> np.ndarray:
    flat = profiles.reshape(len(profiles), -1)
    averages = flat.mean(axis=0)
    uncentred = flat.T @ flat / len(flat)
    total = float(np.sum(kernel * uncentred))
    mean_total = float(averages @ kernel @ averages)
    diagonal, diagonal_mean = 0., 0.
    for frame in range(profiles.shape[1]):
        block = slice(21 * frame, 21 * (frame + 1))
        diagonal += float(np.sum(kernel[block, block] * uncentred[block, block]))
        diagonal_mean += float(averages[block] @ kernel[block, block] @ averages[block])
    cross_mean = mean_total - diagonal_mean
    return np.array([diagonal, cross_mean, total - diagonal - cross_mean, total])


def diagnose(panel, covariates, banks: dict[str, np.ndarray], stage2: dict, anchor: np.ndarray, offsets: np.ndarray) -> dict:
    """Score only development banks using intact and frame-shuffled donor windows."""
    intact = banks["empirical_windows"]
    shuffled = {f"shuffle_{seed}": permute_draws(intact, offsets, seed) for seed in SHUFFLE_SEEDS}
    profiles = {**banks, **shuffled}
    coords = {arm: tuple(stage2["landscape"]["choices"][arm]["selected_log2"]) for arm in ANCHORS}
    weights = budget._macro_weights([s.outing for s in panel.contexts])
    velocities = np.concatenate([covariates[seq.outing][seq.start:seq.stop, 0] for seq in panel.contexts])
    # Local native contexts refer to the concatenated query array.
    contexts = [replace(seq, start=int(lo), stop=int(hi)) for seq, lo, hi in zip(panel.contexts, offsets[:-1], offsets[1:])]
    reports = {}
    for arm, z in coords.items():
        config = native_config(z)
        nominal = 0.
        terms = {name: np.zeros(4) for name in profiles}
        maximum_error = 0.
        for weight, seq in zip(weights, contexts):
            lo, hi = seq.start, seq.stop
            v, dt = velocities[lo:hi], seq.intervals()
            nominal += weight * float(rate.nominal_summary(v, dt, config)[0][-1])
            kernel = quadratic_map_for_config(tuple(v), tuple(dt), config)
            for name, draws in profiles.items():
                rows = draws[:, lo:hi]
                projection = projected_terms(kernel, rows)
                native = a2.rollout_costs_for_config(rows, v, dt, config, np.zeros((1, 3)))["loss"].mean()
                require(np.isclose(projection[-1], native, rtol=1e-10, atol=1e-10), "matched_budget_projected_loss_parity")
                maximum_error = max(maximum_error, abs(float(native - projection[-1])))
                terms[name] += weight * projection
        for name in shuffled:
            require(np.allclose(terms[name][:2], terms["empirical_windows"][:2], atol=1e-10, rtol=1e-10),
                    "matched_budget_shuffle_marginal_or_mean_changed")
        reports[arm] = {"log2": z, "nominal_loss": nominal, "maximum_projection_error": maximum_error,
                        "nominal": budget.native_nominal(contexts, velocities, config, anchor),
                        "laws": {name: {"projected_terms": values.tolist(), "total_loss": float(nominal + values[-1])}
                                 for name, values in terms.items()}}
    boundary = []
    lowest = float(BASE_WEIGHTS[1] * np.exp2(BOUNDS[1][0]))
    for factor in FLOOR_FACTORS:
        z = (coords["empirical_windows"][0], float(np.log2(factor * lowest / BASE_WEIGHTS[1])))
        config = native_config(z)
        observed = 0.
        for weight, seq in zip(weights, contexts):
            lo, hi = seq.start, seq.stop
            score = a2.rollout_costs_for_config(intact[:, lo:hi], velocities[lo:hi], seq.intervals(), config, a2.TASKS)
            observed += weight * float(score["loss"].mean())
        boundary.append({"curvature_change_weight": factor * lowest, "log2": z, "predicted_window_loss": observed,
                         "nominal": budget.native_nominal(contexts, velocities, config, anchor)})
    gaps = {name: reports["empirical"]["laws"][name]["total_loss"] - reports["empirical_windows"]["laws"][name]["total_loss"]
            for name in profiles}
    return {"protocol": PROTOCOL, "moment_component_order": ["time_diagonal", "cross_time_mean", "cross_time_covariance", "total"],
            "fixed_policy_scores": reports, "frame_empirical_policy_minus_window_policy": gaps,
            "focused_boundary_slice": boundary}
