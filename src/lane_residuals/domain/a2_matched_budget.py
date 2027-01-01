"""Matched whole-outing calibration and paired observed-outing scoring."""

from functools import lru_cache
from itertools import combinations
from typing import Callable

import numpy as np

from . import a2_budget_pilot as pilot, a2_continuous_rate as continuous, a2_rate_design as rate
from . import a2_joint_weights as joint, planner_parameter_selection as a2
from .a2_joint_dynamics import BOUNDS, RiccatiMap, _layout, _rollout, native_config
from .artifact_registry import require

REVISION = "a2-matched-budget-observed-v2"
ARMS = ("empirical_windows", "one_state_ar")
BUDGETS = pilot.BUDGETS
DRAWS = pilot.DRAWS
PREFIX = pilot.PREFIX
SEED = pilot.SEED
MARGIN = .02
FAMILY_ALPHA = .05
CONFIRMATORY_BUDGETS = BUDGETS[:-1]
CONFIDENCE = 1 - 2 * FAMILY_ALPHA / (len(ARMS) * len(CONFIRMATORY_BUDGETS))
MINIMUM_INFERENCE_OUTINGS = 5
MAX_FRAMES = rate.PROTOCOL["maximum_frames"]
PROTOCOL = {
    "revision": REVISION, "a2_revision": a2.REVISION, "stage2_revision": joint.REVISION,
    "calibration": "original_five_labelled_outings_all_subsets_at_each_budget",
    "queries": "stage2_contexts_supported_by_intact_windows_from_each_calibration_outing",
    "budget_sizes": list(BUDGETS), "arms": list(ARMS), "draws": DRAWS, "prefix_draws": PREFIX, "seed": SEED,
    "candidate_design": "frozen_stage2_box_mesh_sobol_and_metadata_only_feasibility_boundary_points",
    "bounds_log2": [list(bounds) for bounds in BOUNDS], "mesh_step_log2": joint.STEP,
    "sobol_seed": joint.SOBOL_SEED, "sobol_points": 2 ** joint.SOBOL_POWER,
    "gate_boundary_tolerance_log2": continuous.LOG_RESOLUTION,
    "tie_rule": "a2_absolute_tolerance_default_then_lexicographic_log2",
    "loss": a2.PROTOCOL["loss"], "nominal_limits": rate.PROTOCOL["nominal_peak_limits"],
    "nominal_tracking_allowance": rate.PROTOCOL["tracking_allowance"],
    "evaluation": "frozen_policies_on_observed_residuals_of_prospectively_locked_independent_outings",
    "held_contexts_per_outing": a2.CONTEXTS_PER_OUTING, "maximum_context_frames": MAX_FRAMES,
    "held_relative_loss": "equal_outing_mean_of_subset_mean_loss_divided_by_full_budget_window_loss_minus_one",
    "equivalence_margin": MARGIN, "family_alpha": FAMILY_ALPHA, "contrast_ci_level": CONFIDENCE,
    "minimum_outings_for_inference": MINIMUM_INFERENCE_OUTINGS,
    "confirmatory_budgets": list(CONFIRMATORY_BUDGETS),
    "primary_efficiency_rule": "ar_upper_below_positive_margin_and_windows_lower_above_positive_margin",
    "failure_rule": "retain_failed_subsets_and_outings_no_claim_with_missing_pairs_or_failed_nominal_gates",
}


def memberships(ids: list[str]) -> list[tuple[str, ...]]:
    """Use each composition once at each predeclared whole-outing budget."""
    require(len(ids) == len(set(ids)) == BUDGETS[-1], "matched_budget_calibration_cardinality")
    return [subset for budget in BUDGETS for subset in combinations(sorted(ids), budget)]


def scenarios(spec, conditions: np.ndarray) -> list[pilot.Sequence]:
    candidates = pilot.eligible_sequences(spec.outing_id, spec.rows["estimate_source_time_ns_decimal"],
                                         spec.offsets, conditions[:, 0])
    return [row for row in candidates if row.length <= MAX_FRAMES]


def common_panel(contexts: list[pilot.Sequence], donors: dict[str, list[pilot.Sequence]]) -> pilot.Panel:
    """Apply one cadence-support intersection before accessing calibration labels."""
    shared, windows, rejected = [], [], []
    for query in contexts:
        eligible = {oid: pilot.donor_windows(query, donors[oid]) for oid in sorted(donors)}
        if all(eligible.values()):
            shared.append(query)
            windows.append(eligible)
        else:
            rejected.append({**query.record(), "unsupported_donor_outings": [oid for oid in eligible if not eligible[oid]]})
    require({row.outing for row in shared} == {row.outing for row in contexts}, "matched_budget_empty_query_outing")
    return pilot.Panel(tuple(shared), tuple(windows), {"rejected_contexts": rejected})


def _macro_weights(outing_ids: list[str]) -> np.ndarray:
    groups = sorted(set(outing_ids))
    return np.array([1 / (len(groups) * outing_ids.count(oid)) for oid in outing_ids])


def _nominal_gate(tracking, anchor, probe_ratios, peaks) -> dict:
    limit = (1 + rate.PROTOCOL["tracking_allowance"]) * anchor
    return {"failures": rate._candidate_reasons(tracking, limit, probe_ratios, np.asarray(peaks)),
            "tracking_by_outing": np.asarray(tracking).tolist(), "tracking_limits_by_outing": np.asarray(limit).tolist(),
            "maximum_probe_ratio": float(np.max(probe_ratios)), "nominal_peak_acceleration_and_jerk": list(peaks)}


class CalibrationScorer:
    """Reuse Stage 2's Riccati graph and observed-clock rollout on the shared panel."""

    def __init__(self, panel: pilot.Panel, conditions: np.ndarray, offsets: np.ndarray):
        self.conditions = conditions
        self.offsets = offsets
        clocks = [(conditions[lo:hi, 0], seq.intervals())
                  for seq, lo, hi in zip(panel.contexts, offsets[:-1], offsets[1:])]
        self.outings = [seq.outing for seq in panel.contexts]
        self.count = len(clocks)
        self.weights = _macro_weights(self.outings)
        ids = np.asarray(self.outings)
        self.groups = [ids == oid for oid in sorted(set(ids))]
        self.queries = _layout(clocks)
        self.nominal_layout = _layout(clocks + list(continuous._probes()))
        speeds, inverse = np.unique(self.nominal_layout.speed, return_inverse=True)
        self.mapping = RiccatiMap(speeds)
        self.nominal_indices = inverse.reshape(self.nominal_layout.speed.shape)
        self.query_indices = self.nominal_indices[:self.count, :self.queries.speed.shape[1]]
        self.flat_indices = self.query_indices[self.queries.valid]
        self.passive_tracking = a2.passive_probes()
        self.nominal = lru_cache(maxsize=None)(self._nominal)
        self.anchor = np.min([self.nominal((float(np.log2(scale)), 0.))[1] for scale in a2.SCALES], axis=0)

    def _nominal(self, z: tuple[float, float]) -> tuple[np.ndarray, np.ndarray, np.ndarray, tuple[float, ...], np.ndarray]:
        maps = self.mapping(z, False)
        values, acceleration, jerk = _rollout(self.nominal_layout, maps[self.nominal_indices, :3], a2.TASKS)
        nominal = values[:self.count, :, :, 0].mean(axis=1)
        tracking = np.array([nominal[mask, 0].mean() for mask in self.groups])
        probes = values[self.count:, :, 0, 0] / self.passive_tracking
        peaks = tuple(max(float(np.max(np.abs(part), initial=0.)) for part in series) for series in (acceleration, jerk))
        require(np.isfinite(maps).all() and np.isfinite(nominal).all() and np.isfinite(probes).all()
                and np.isfinite(peaks).all(), "matched_budget_nonfinite_nominal")
        return maps, tracking, probes, peaks, self.weights @ nominal

    def gate(self, z: tuple[float, float]) -> dict:
        _, tracking, probes, peaks, _ = self.nominal(z)
        return _nominal_gate(tracking, self.anchor, probes, peaks)

    def draws(self, z: tuple[float, float], profiles: np.ndarray) -> np.ndarray:
        """Return normalized macro components per draw at one fixed policy."""
        maps, _, _, _, nominal = self.nominal(z)
        forces = np.zeros((*self.queries.speed.shape, profiles.shape[1], 1))
        forces[self.queries.valid, :, 0] = np.einsum("fdi,fi->fd", profiles, maps[self.flat_indices, 3:, 0], optimize=False)
        starts = np.zeros((profiles.shape[1], 3))
        paired, _, _ = _rollout(self.queries, maps[self.query_indices, :3], starts, forces=forces)
        components = np.einsum("n,ndc->dc", self.weights, paired[..., 0], optimize=False) + nominal
        require(np.isfinite(components).all(), "matched_budget_nonfinite_calibration_loss")
        return np.column_stack((components, components.sum(axis=1)))


def feasible_catalogue(gate: Callable[[tuple[float, float]], dict]) -> list[tuple[float, float]]:
    """Freeze a joint catalogue from training metadata and the Stage 2 geometry alone."""
    from scipy.stats import qmc

    axes = tuple(np.linspace(lo, hi, round((hi - lo) / joint.STEP) + 1) for lo, hi in BOUNDS)
    mesh = {(i, j): (float(a), float(b)) for i, a in enumerate(axes[0]) for j, b in enumerate(axes[1])}

    def passes(z):
        return not gate(z)["failures"]

    feasible = {z for z in mesh.values() if passes(z)}
    for (i, j), left in mesh.items():
        for neighbour in ((i + 1, j), (i, j + 1)):
            right = mesh.get(neighbour)
            if right is not None and (left in feasible) != (right in feasible):
                yes, no = (left, right) if left in feasible else (right, left)
                feasible.add(joint._passing_end(yes, no, passes)[0])
    lo, hi = np.asarray(BOUNDS).T
    explorer = qmc.Sobol(d=2, seed=joint.SOBOL_SEED)
    for row in qmc.scale(explorer.random_base2(joint.SOBOL_POWER), lo, hi):
        z = tuple(map(float, row))
        if passes(z):
            feasible.add(z)
    require(len(feasible) >= 2, "matched_budget_fewer_than_two_feasible_policies")
    return sorted(feasible)


def select_calibration(scorer: CalibrationScorer, catalogue: list[tuple[float, float]], banks: dict,
                       native_passes: Callable[[int], bool]) -> dict:
    require(bool(banks) and all(v.shape == (DRAWS, len(scorer.conditions), 21) and np.isfinite(v).all()
                                for v in banks.values()), "matched_budget_finite_bank_shape")
    names = list(banks)
    joined = np.ascontiguousarray(np.concatenate(tuple(banks.values())).transpose(1, 0, 2))
    losses = np.empty((len(catalogue), len(names), 2))
    for i, z in enumerate(catalogue):
        values = scorer.draws(z, joined)[:, -1].reshape(len(names), DRAWS)
        losses[i, :, 0] = values.mean(axis=1)
        losses[i, :, 1] = values[:, :PREFIX].mean(axis=1)

    def choice(values):
        order = np.argsort(values, kind="stable").tolist()
        best = next((i for i in order if native_passes(i)), None)
        require(best is not None, "matched_budget_no_native_feasible_policy")
        tied = [int(i) for i in np.flatnonzero(values <= values[best] + a2.PROTOCOL["numerical_tie_tolerance"])]
        tied.sort(key=lambda i: (catalogue[i] != (0., 0.), i))
        return next(i for i in tied if native_passes(i))

    selections = {}
    for i, name in enumerate(names):
        winner = choice(losses[:, i, 0])
        prefix = choice(losses[:, i, 1])
        selections[name] = {"status": "selected", "candidate": winner, "prefix_candidate": prefix,
                            "prefix_agrees": winner == prefix, "coordinates": catalogue[winner],
                            "selection_loss": float(losses[winner, i, 0]),
                            "losses_by_candidate_full_and_prefix": losses[:, i].tolist()}
    return selections


def native_nominal(contexts: list[pilot.Sequence], speeds: np.ndarray, config, anchor: np.ndarray) -> dict:
    """Recheck nominal gates with the native a2 solver and original sample clocks."""
    ids = np.asarray([seq.outing for seq in contexts])
    rows = [rate.nominal_summary(speeds[seq.start:seq.stop], seq.intervals(), config) for seq in contexts]
    values = np.array([row[0][0] for row in rows])
    tracking = np.array([values[ids == oid].mean() for oid in sorted(set(ids))])
    probes = [rate.nominal_summary(v, dt, config) for v, dt in continuous._probes()]
    ratios = np.array([row[1] for row in probes]) / a2.passive_probes()
    peaks = np.array([row[2] for row in rows + probes]).max(axis=0).tolist()
    return _nominal_gate(tracking, anchor, ratios, peaks)


def observed_nominal_anchor(speeds: np.ndarray, contexts: list[pilot.Sequence]) -> float:
    """Best clean tracking on the original discrete grid for this outing."""
    require(bool(contexts) and len({seq.outing for seq in contexts}) == 1, "matched_budget_observed_contexts")
    return min(float(np.mean([rate.nominal_summary(speeds[s.start:s.stop], s.intervals(), a2.config(i))[0][0]
                              for s in contexts])) for i in range(len(a2.CANDIDATES)))


def observed_outing(y: np.ndarray, speeds: np.ndarray, contexts: list[pilot.Sequence], candidates: dict,
                    *, nominal_anchor: float | None = None) -> dict:
    """Apply each frozen policy to the same observed residuals and nominal checks."""
    require(bool(contexts) and len({seq.outing for seq in contexts}) == 1, "matched_budget_observed_contexts")
    anchor = observed_nominal_anchor(speeds, contexts) if nominal_anchor is None else nominal_anchor
    require(np.isfinite(anchor) and anchor >= 0., "matched_budget_observed_nominal_anchor")
    scored = {}
    for index, z in candidates.items():
        config = native_config(tuple(z))
        records = []
        for seq in contexts:
            lo, hi = seq.start, seq.stop
            native = a2.rollout_costs_for_config(y[None, lo:hi], speeds[lo:hi], seq.intervals(), config, a2.TASKS)
            records.append({"sequence_index": seq.index,
                            "metrics": {key: float(native[key].mean()) for key in a2.METRICS}})
        observed = {key: float(np.mean([row["metrics"][key] for row in records])) for key in a2.METRICS}
        require(np.isfinite(list(observed.values())).all() and observed["loss"] > 0., "matched_budget_observed_loss")
        scored[index] = {"observed": observed, "sequence_scores": records,
                         "nominal": native_nominal(contexts, speeds, config, np.array([anchor]))}
    return scored


def _paired_interval(relative: list[float]) -> dict:
    from scipy.stats import t

    n = len(relative)
    mean = float(np.mean(relative))
    se = float(np.std(relative, ddof=1) / np.sqrt(n)) if n >= 2 else None
    radius = None if se is None else float(t.ppf((1 + CONFIDENCE) / 2, n - 1)) * se
    interval = None if radius is None else [mean - radius, mean + radius]
    decision, non_inferior = "descriptive_few_outings", False
    if n >= MINIMUM_INFERENCE_OUTINGS:
        low, high = interval
        non_inferior = high < MARGIN
        decision = ("equivalent" if -MARGIN < low and high < MARGIN else
                    "better_beyond_margin" if high < -MARGIN else
                    "worse_beyond_margin" if low > MARGIN else "inconclusive")
    return {"mean_relative_difference": mean, "paired_outing_standard_error": se,
            "interval": interval, "confidence": CONFIDENCE, "decision": decision, "non_inferior": non_inferior}


def summarize(trials: list[dict], outings: dict[str, dict]) -> dict:
    """Average calibration compositions within each outing before inference."""
    require(bool(outings), "matched_budget_missing_observed_outings")
    full, = [trial for trial in trials if trial["budget"] == BUDGETS[-1]]
    reference = full["choices"][ARMS[0]]["candidate"]
    ids = sorted(outings)
    result = {}
    for budget in BUDGETS:
        rows = [row for row in trials if row["budget"] == budget]
        methods = {}
        for arm in ARMS:
            successful = [row["choices"][arm]["candidate"] for row in rows
                          if row["choices"][arm]["status"] == "selected"]
            missing = len(rows) - len(successful)
            outcomes = []
            for oid in ids:
                scores = outings[oid]
                ref = scores[reference]
                relative = [(scores[index]["observed"]["loss"] / ref["observed"]["loss"] - 1.)
                            for index in successful]
                passes = not ref["nominal"]["failures"] and all(not scores[index]["nominal"]["failures"] for index in successful)
                outcomes.append({"outing_id": oid, "reference": ref["observed"]["loss"],
                                 "subset_relative_loss_differences": relative, "nominal_passes": passes,
                                 "relative_difference": float(np.mean(relative)) if relative else None})
            stats = _paired_interval([o["relative_difference"] for o in outcomes]) if successful else {}
            passes = all(o["nominal_passes"] for o in outcomes)
            decision = ("incomplete_fits" if missing else "nominal_gate_failed" if not passes
                        else "descriptive_full_budget" if budget not in CONFIRMATORY_BUDGETS else stats["decision"])
            non_inferior = (not missing and passes and budget in CONFIRMATORY_BUDGETS and stats["non_inferior"])
            methods[arm] = {**stats, "decision": decision, "non_inferior": non_inferior, "expected_subsets": len(rows),
                            "successful_subsets": len(successful), "outings": outcomes}
        # A failed equivalence test for windows is insufficient evidence of their shortfall.
        supported = (budget in CONFIRMATORY_BUDGETS
                     and methods["one_state_ar"]["non_inferior"]
                     and methods["empirical_windows"]["decision"] == "worse_beyond_margin")
        matched = {"scope": "secondary_descriptive_same_budget"}
        if all(methods[arm]["successful_subsets"] == len(rows) for arm in ARMS):
            differences = [(1 + ar["relative_difference"]) / (1 + emp["relative_difference"]) - 1
                           for emp, ar in zip(methods[ARMS[0]]["outings"], methods[ARMS[1]]["outings"])]
            matched.update(mean_relative_difference=float(np.mean(differences)), relative_differences_by_outing=differences,
                           paired_outing_interval=_paired_interval(differences)["interval"])
        result[str(budget)] = {"methods": methods, "relative_data_efficiency_supported": supported,
                               "one_state_ar_minus_equal_budget_windows": matched}
    return {"reference_candidate": reference, "outings": len(ids), "budgets": result,
            "uncertainty_unit": "physical_held_outing"}
