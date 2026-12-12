"""Seal repeated budget choices before opening independently held residuals."""

from dataclasses import replace
from functools import lru_cache
import hashlib
from itertools import count
from pathlib import Path
import time

import numpy as np

from ..domain import a2_budget_pilot as pilot, a2_matched_budget as policy, a2_window_dependence as dependence
from ..domain import planner_parameter_selection as a2
from ..domain.a2_joint_dynamics import BOUNDS, native_config
from ..domain.artifact_registry import require
from ..io import a2_budget_pilot as reader, a2_matched_budget as evidence, development_experiment as original
from ..io.numeric_export_inputs import equal
from ..modeling.matched_one_state_ar import OneStateAR
from . import a2_budget_pilot as guarded
from .locked_development_export import write

PLAN = "matched_budget_plan.private.json"
CHOICES = "matched_budget_choices.private.json"
EVALUATION = "matched_budget_observed.private.json"
EVALUATION_CLAIM = "observed_evaluation_claim.private.json"
AFTER_CLAIM_FAILURE = "observed_evaluation_failure_after_claim.private.json"
DIAGNOSTICS = "temporal_and_boundary_diagnostics.private.json"
FROZEN = "a2_matched_budget_choices_frozen"
COMPLETE = "a2_matched_budget_observed_evaluation_complete"


def _setup(args: dict, pins: dict):
    inputs, output, source = guarded._setup(args)
    watched = {}
    verified = evidence.development_evidence(args, inputs, source, output, watched, **pins)
    return inputs, output, verified, watched


def _queries(inputs, accepted, watched):
    specs = (*inputs.calibration, inputs.audit_outing)
    fold = accepted.layout["fold"]
    require(fold["validation_outing"] == inputs.outer_held and fold["training_outings"] == [s.outing_id for s in specs],
            "matched_budget_original_frozen_roles")
    covariates, eligible = {}, {}
    for spec in specs:
        covariates[spec.outing_id], watched[spec.archive] = reader.open_accepted_outing(spec, labels=False)
        eligible[spec.outing_id] = pilot.eligible_sequences(spec.outing_id, spec.rows["estimate_source_time_ns_decimal"],
                                                          spec.offsets, covariates[spec.outing_id][:, 0])
    records = {spec.outing_id: [
        {**seq.record(), "status": "eligible",
         "source_start_ns_decimal": str(int(spec.rows["estimate_source_time_ns_decimal"][seq.start]))}
        for seq in eligible[spec.outing_id]] for spec in specs}
    contexts = a2.context_descriptors(records, fold["training_outings"])
    equal(contexts, accepted.layout["training_contexts"], "matched_budget_stage2_original_contexts")
    parent = [seq for oid in fold["training_outings"] for seq in pilot.spread(eligible[oid], a2.CONTEXTS_PER_OUTING)]
    require(len(parent) == len(contexts) and all(3 <= seq.length <= policy.MAX_FRAMES for seq in parent)
            and [(seq.outing, seq.index, seq.start, seq.stop) for seq in parent] ==
            [(row["outing_id"], row["original_sequence_index"], row["original_start_row"], row["original_stop_row"])
             for row in contexts], "matched_budget_query_sequence_identity")
    donors = {spec.outing_id: eligible[spec.outing_id] for spec in inputs.calibration}
    panel = policy.common_panel(parent, donors)
    conditions, offsets = pilot.panel_layout(panel, covariates)
    return panel, covariates, conditions, offsets


def _roster_summary(outing_ids) -> dict:
    ids = sorted(outing_ids)
    return {"outing_ids": ids, "reporting_mode": "inferential" if len(ids) >= policy.MINIMUM_INFERENCE_OUTINGS else "descriptive"}


def _plan(panel, catalogue, scorer, inputs, identity, roster):
    return {"protocol": policy.PROTOCOL, "identity": identity,
            "labelled_calibration_outings": [s.outing_id for s in inputs.calibration],
            "development_query_outings": sorted(set(s.outing for s in panel.contexts)),
            "excluded_prior_outer_outing": inputs.outer_held,
            "held_roster": _roster_summary(roster),
            "parent_context_count": len(panel.contexts) + len(panel.support["rejected_contexts"]),
            "rejected_contexts": panel.support["rejected_contexts"],
            "contexts": [seq.record() for seq in panel.contexts],
            "donor_geometry_sha256": reader.value_sha256(panel.donors),
            "nominal_anchor_by_query_outing": scorer.anchor.tolist(), "catalogue": catalogue,
            "held_outcomes_opened": False}


def _labels(inputs, watched):
    blocks = {}
    for spec in inputs.calibration:
        block, state = reader.open_accepted_outing(spec, labels=True)
        require(watched.get(spec.archive, state) == state, "matched_budget_calibration_archive_changed")
        watched[spec.archive] = state
        blocks[spec.outing_id] = block
    return blocks


def _bank_sha(profiles: np.ndarray) -> str:
    return hashlib.sha256(np.asarray(profiles, dtype="<f8").tobytes()).hexdigest()


def _arms(blocks, members, panel, conditions, offsets, fit_path):
    start = time.perf_counter()
    replay = np.empty((len(panel.contexts), pilot.DRAWS), dtype=bool)
    window = pilot.empirical_profiles(panel, {oid: blocks[oid].y for oid in members}, exact_replay=replay, seed=policy.SEED)
    records = {"empirical_windows": {"status": "sampled", "sampling_seconds": time.perf_counter() - start,
                                     "draw_sha256": _bank_sha(window), "exact_query_replays_by_context": replay.sum(axis=1).tolist()}}
    try:
        ar, fit = guarded._fit_panel([blocks[oid] for oid in members], conditions, offsets, fit_path)
        records["one_state_ar"] = {**fit, "status": "sampled" if ar is not None else "fit_not_converged"}
        if ar is not None and not np.isfinite(ar).all():
            records["one_state_ar"].update(status="fit_or_sampling_failed", reason_private="nonfinite_ar_samples")
            ar = None
    except (ValueError, RuntimeError, ArithmeticError, np.linalg.LinAlgError) as error:
        ar = None
        records["one_state_ar"] = {"status": "fit_or_sampling_failed", "error_type": type(error).__name__,
                                   "reason_private": str(error)[:500]}
        if fit_path.is_file():
            records["one_state_ar"]["fit_state_sha256"] = original.sha(fit_path)
    banks = {"empirical_windows": window}
    if ar is not None:
        records["one_state_ar"]["draw_sha256"] = _bank_sha(ar)
        banks["one_state_ar"] = ar
    return records, banks


def _packed_contexts(panel, offsets):
    return [replace(seq, start=int(lo), stop=int(hi)) for seq, lo, hi in zip(panel.contexts, offsets[:-1], offsets[1:])]


def _native_calibration_parity(trials, banks, contexts, speeds, anchor, catalogue):
    weights = policy._macro_weights([s.outing for s in contexts])
    maximum = 0.
    checked = []
    for trial in trials:
        for arm, choice in trial["choices"].items():
            if choice["status"] != "selected":
                continue
            bank = banks[trial["subset_index"], arm]
            selected = choice["candidate"]
            prefix = choice["prefix_candidate"]
            for candidate in dict.fromkeys((selected, prefix)):
                config = native_config(catalogue[candidate])
                values = np.zeros(pilot.DRAWS)
                for weight, seq in zip(weights, contexts):
                    lo, hi = seq.start, seq.stop
                    costs = a2.rollout_costs_for_config(bank[:, lo:hi], speeds[lo:hi], seq.intervals(), config, a2.TASKS)
                    values += weight * costs["loss"].mean(axis=1)
                actual = np.array([values.mean(), values[:policy.PREFIX].mean()])
                expected = choice["losses_by_candidate_full_and_prefix"][candidate]
                require(np.allclose(actual, expected, atol=1e-10, rtol=1e-10), "matched_budget_native_calibration_loss_parity")
                require(not policy.native_nominal(contexts, speeds, config, anchor)["failures"],
                        "matched_budget_native_calibration_nominal_gate")
                maximum = max(maximum, float(np.max(np.abs(actual - expected))))
            checked.append([trial["subset_index"], arm, selected, prefix])
    return {"passed": True, "choices_checked": len(checked), "checked_choices": sorted(checked),
            "additional_distinct_prefix_choices_checked": sum(row[2] != row[3] for row in checked),
            "maximum_loss_absolute_error": maximum}


def select(*, held_cohort: Path | None = None, pins: dict, **args) -> dict:
    inputs, output, verified, watched = _setup(args, pins)
    lock = held_cohort if held_cohort is not None else verified.held_cohort_path
    output.mkdir(mode=0o700, exist_ok=False)
    phase = "outcome_blind_roster"
    start = time.perf_counter()
    try:
        cohort_pin = verified.identity["held_cohort_sha256"]
        roster = evidence.held_roster(lock, cohort_pin, verified, watched)
        phase = "metadata_and_policy_catalogue"
        panel, _, conditions, offsets = _queries(inputs, verified.accepted, watched)
        packed = _packed_contexts(panel, offsets)
        scorer = policy.CalibrationScorer(panel, conditions, offsets)
        catalogue = policy.feasible_catalogue(scorer.gate)
        plan = _plan(panel, catalogue, scorer, inputs, verified.identity, roster)
        write(output / PLAN, plan)
        print(f"Frozen catalogue of {len(catalogue)} proposed feasible policies on {len(packed)} common development contexts.", flush=True)
        phase = "matched_calibration_fits"
        blocks = _labels(inputs, watched)
        subsets = output / "calibration_subsets.private"
        subsets.mkdir(mode=0o700)
        trials, all_banks = [], {}
        for index, members in enumerate(policy.memberships(list(blocks)), start=1):
            path = subsets / f"{index:02d}_one_state_ar.private.json"
            timings, banks = _arms(blocks, members, panel, conditions, offsets, path)
            row = {"subset_index": index, "budget": len(members), "calibration_outings": members,
                   "labelled_frames": sum(len(blocks[oid].y) for oid in members), "sampling": timings}
            write(subsets / f"{index:02d}_sampling.private.json", row)
            trials.append(row)
            all_banks.update({(index, name): values for name, values in banks.items()})
            print(f"Calibration subset {index:02d}, budget {len(members)}, AR {timings['one_state_ar']['status']}.", flush=True)
        phase = "matched_policy_selection"

        @lru_cache(maxsize=None)
        def native_gate(index):
            return policy.native_nominal(packed, conditions[:, 0], native_config(catalogue[index]), scorer.anchor)

        print("Scoring every sampler on the same frozen policy catalogue.", flush=True)
        scoring_start = time.perf_counter()
        chosen = policy.select_calibration(scorer, catalogue, all_banks, lambda i: not native_gate(i)["failures"])
        scoring_seconds = time.perf_counter() - scoring_start
        for row in trials:
            index = row["subset_index"]
            row["choices"] = {arm: chosen.get((index, arm), {"status": row["sampling"][arm]["status"]})
                              for arm in policy.ARMS}
        phase = "native_choice_parity"
        parity = _native_calibration_parity(trials, all_banks, packed, conditions[:, 0], scorer.anchor, catalogue)
        guarded._recheck(args, verified.identity["source"], watched)
        report = {"status": FROZEN, "protocol": policy.PROTOCOL, "identity": verified.identity, "plan_sha256": original.sha(output / PLAN),
                  "native_choice_parity": parity, "trials": trials, "held_outcomes_opened": False,
                  "catalogue_scoring_seconds": scoring_seconds, "seconds": time.perf_counter() - start}
        write(output / CHOICES, report)
        return report
    except Exception as error:
        write(output / "selection_failure.private.json", {"phase": phase, "error_type": type(error).__name__, "message": str(error)})
        raise


def _frozen(inputs, output, verified, choice_sha256, watched):
    sealed = evidence.pinned(output / CHOICES, choice_sha256, watched)
    require(sealed["status"] == FROZEN and sealed["held_outcomes_opened"] is False
            and sealed["native_choice_parity"]["passed"] is True, "matched_budget_selection_seal_required")
    equal(sealed["identity"], verified.identity, "matched_budget_frozen_identity")
    equal(sealed["protocol"], policy.PROTOCOL, "matched_budget_frozen_protocol")
    plan = evidence.pinned(output / PLAN, sealed["plan_sha256"], watched)
    equal(plan["protocol"], policy.PROTOCOL, "matched_budget_plan_protocol")
    equal(plan["identity"], verified.identity, "matched_budget_plan_identity")
    require(plan["held_outcomes_opened"] is False, "matched_budget_plan_outcome_access")
    declared = plan["held_roster"]
    ids = declared["outing_ids"]
    require(type(ids) is list and bool(ids) and all(type(oid) is str for oid in ids)
            and len(ids) == len(set(ids)) and declared == _roster_summary(ids), "matched_budget_frozen_roster")
    members = policy.memberships([s.outing_id for s in inputs.calibration])
    catalogue = [tuple(row) for row in plan["catalogue"]]
    require(len(catalogue) >= 2 and list(sorted(set(catalogue))) == catalogue
            and all(len(z) == 2 and all(lo <= x <= hi for x, (lo, hi) in zip(z, BOUNDS)) for z in catalogue),
            "matched_budget_frozen_policy_catalogue")
    trials = sealed["trials"]
    require(len(trials) == len(members), "matched_budget_trial_coverage")
    checked = []
    picked = {}
    for index, (row, group) in enumerate(zip(trials, members), start=1):
        require(row["subset_index"] == index and tuple(row["calibration_outings"]) == group and row["budget"] == len(group)
                and set(row["choices"]) == set(policy.ARMS) and row["choices"][policy.ARMS[0]]["status"] == "selected",
                "matched_budget_trial_identity")
        for arm, choice in row["choices"].items():
            if choice["status"] == "selected":
                candidate, prefix = choice["candidate"], choice["prefix_candidate"]
                require(all(type(i) is int and 0 <= i < len(catalogue) for i in (candidate, prefix))
                        and choice["prefix_agrees"] is (candidate == prefix)
                        and tuple(choice["coordinates"]) == catalogue[candidate], "matched_budget_frozen_policy_identity")
                picked[candidate] = catalogue[candidate]
                checked.append([index, arm, candidate, prefix])
            else:
                require(arm == "one_state_ar" and choice["status"] in {"fit_not_converged", "fit_or_sampling_failed"},
                        "matched_budget_frozen_fit_failure_state")
    native = sealed["native_choice_parity"]
    require(len(checked) == native["choices_checked"] and sorted(checked) == native["checked_choices"]
            and sum(row[2] != row[3] for row in checked) == native["additional_distinct_prefix_choices_checked"],
            "matched_budget_native_seal_coverage")
    return sealed, plan, picked


def _record_evaluation_failure(output: Path, claimed: bool, record: dict) -> None:
    if claimed:
        write(output / AFTER_CLAIM_FAILURE, record)
        return
    for attempt in count(1):
        try:
            write(output / f"observed_evaluation_failure_before_claim_{attempt:03d}.private.json", record)
            return
        except FileExistsError:
            continue


def evaluate(*, choice_sha256: str, held_manifest: Path, held_manifest_sha256: str, held_cohort: Path | None,
             pins: dict, **args) -> dict:
    inputs, output, verified, watched = _setup(args, pins)
    for name in (EVALUATION, EVALUATION_CLAIM):
        if (output / name).exists() or (output / name).is_symlink():
            raise FileExistsError(output / name)
    sealed, plan, picked = _frozen(inputs, output, verified, choice_sha256, watched)
    phase = "outcome_blind_roster_and_archive_metadata"
    claimed = False
    started = time.perf_counter()
    try:
        lock = held_cohort if held_cohort is not None else verified.held_cohort_path
        holdings, exposure = evidence.held_archives(lock, held_manifest, held_manifest_sha256, verified, output, watched)
        equal(_roster_summary(row.spec.outing_id for row in holdings), plan["held_roster"], "matched_budget_evaluation_roster")
        guarded._recheck(args, verified.identity["source"], watched)
        phase = "exclusive_evaluation_claim"
        write(output / EVALUATION_CLAIM, {"choice_sha256": choice_sha256, "held_manifest_sha256": held_manifest_sha256,
                                         "held_cohort_sha256": verified.identity["held_cohort_sha256"],
                                         "held_outings": len(holdings), "exposure_registry": exposure})
        claimed = True
        phase = "observed_residual_scoring"
        rows, evidence_by_outing = {}, {}
        for held in holdings:
            spec = held.spec
            block, watched[spec.archive] = reader.open_accepted_outing(spec, labels=True)
            require(set(block.archive.arrays["recording_id"].tolist()) <= held.recording_ids, "matched_budget_held_payload_recording_mapping")
            eligible = policy.scenarios(spec, block.x)
            contexts = pilot.spread(eligible, a2.CONTEXTS_PER_OUTING)
            require(bool(contexts), "matched_budget_locked_outing_lacks_eligible_contexts")
            rows[spec.outing_id] = policy.observed_outing(block.y, block.x[:, 0], contexts, picked)
            evidence_by_outing[spec.outing_id] = {"eligible_sequences": len(eligible), "contexts": [seq.record() for seq in contexts],
                                                  "numeric_sha256": spec.numeric_sha256}
        contrasts = policy.summarize(sealed["trials"], rows)
        guarded._recheck(args, verified.identity["source"], watched)
        report = {"status": COMPLETE, "protocol": policy.PROTOCOL, "choice_sha256": choice_sha256,
                  "held_manifest_sha256": held_manifest_sha256, "identity": verified.identity,
                  "exposure_registry": exposure,
                  "scope": "observed_residuals_on_independently_locked_physical_outings",
                  "scores_by_outing_and_candidate": rows, "held_evidence": evidence_by_outing,
                  "comparisons": contrasts, "seconds": time.perf_counter() - started}
        write(output / EVALUATION, report)
        return report
    except Exception as error:
        _record_evaluation_failure(output, claimed, {
            "phase": phase, "error_type": type(error).__name__, "message": str(error),
            "choice_sha256": choice_sha256, "held_manifest_sha256": held_manifest_sha256})
        raise


def inspect_held(*, pins: dict, held_cohort: Path | None, **args) -> dict:
    """Report the locked roster size using only provenance metadata."""
    _, _, verified, watched = _setup(args, pins)
    lock = held_cohort if held_cohort is not None else verified.held_cohort_path
    roster = evidence.held_roster(lock, verified.identity["held_cohort_sha256"], verified, watched)
    guarded._recheck(args, verified.identity["source"], watched)
    return {"status": "a2_matched_budget_held_roster_verified", "held_outings": len(roster),
            "cohort_sha256": verified.identity["held_cohort_sha256"],
            "experiment_registry_sha256": verified.experiment_registry_sha256,
            "reporting_mode": _roster_summary(roster)["reporting_mode"],
            "minimum_outings_for_inference": policy.MINIMUM_INFERENCE_OUTINGS}


def diagnose(*, choice_sha256: str, pins: dict, **args) -> dict:
    inputs, output, verified, watched = _setup(args, pins)
    if (output / DIAGNOSTICS).exists() or (output / DIAGNOSTICS).is_symlink():
        raise FileExistsError(output / DIAGNOSTICS)
    sealed, plan, _ = _frozen(inputs, output, verified, choice_sha256, watched)
    panel, covariates, conditions, offsets = _queries(inputs, verified.accepted, watched)
    equal([seq.record() for seq in panel.contexts], plan["contexts"], "matched_budget_diagnostic_panel")
    require(reader.value_sha256(panel.donors) == plan["donor_geometry_sha256"], "matched_budget_diagnostic_donors")
    blocks = _labels(inputs, watched)
    full, = [trial for trial in sealed["trials"] if trial["budget"] == policy.BUDGETS[-1]]
    windows = pilot.empirical_profiles(panel, {oid: block.y for oid, block in blocks.items()}, seed=policy.SEED)
    banks = {"empirical_windows": windows}
    if full["choices"]["one_state_ar"]["status"] == "selected":
        filename = f"{full['subset_index']:02d}_one_state_ar.private.json"
        state = evidence.pinned(output / "calibration_subsets.private" / filename,
                                full["sampling"]["one_state_ar"]["fit_state_sha256"], watched)
        banks["one_state_ar"] = OneStateAR.from_dict(state["state"]).sample(conditions, offsets, sample_count=pilot.DRAWS, seed=policy.SEED)
    require(all(_bank_sha(values) == full["sampling"][arm]["draw_sha256"] for arm, values in banks.items()),
            "matched_budget_diagnostic_bank_replay")
    result = dependence.diagnose(panel, covariates, banks, verified.stage2,
                                 np.asarray(plan["nominal_anchor_by_query_outing"]), offsets)
    guarded._recheck(args, verified.identity["source"], watched)
    report = {"status": "a2_matched_budget_supplement_complete", "choice_sha256": choice_sha256,
              "held_outcomes_opened": False, "result": result}
    write(output / DIAGNOSTICS, report)
    return report
