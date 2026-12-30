"""Plan and seal the successor study's training-only calibration choices."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import subprocess
from time import perf_counter

import numpy as np

from ..domain import a2_budget_pilot as pilot, a2_matched_budget as budget, a2_model_roster as roster
from ..domain.a2_joint_dynamics import native_config
from ..domain.artifact_registry import digest, require
from ..io import a2_successor_holdout as holdout, artifact_registry as registry, development_experiment as original
from ..io.a2_budget_pilot import value_sha256
from ..io.a2_matched_budget import pinned
from ..io.a2_model_roster import load_qualified_variant
from ..io.a2_successor_exposure import exposure_snapshot
from ..io.numeric_export_inputs import equal
from ..io.recording_ingestion import file_state
from ..modeling.matched_ar_variants import CONFIGS, RESTARTS
from ..modeling.matched_flow import CONFIGURATION as FLOW_CONFIGURATION
from ..modeling.matched_flow_calibration import CALIBRATION as FLOW_NUMERIC_SCREEN
from ..modeling.matched_one_state_ar import CONFIGURATION as ONE_STATE_CONFIGURATION
from . import a2_budget_pilot as guarded, a2_matched_budget as historical, a2_model_roster
from .a2_successor_budget_models import fit_banks
from .development_experiment import project_lock
from .locked_development_export import write

PLAN = "successor_budget_plan.private.json"
CHOICES = "successor_budget_choices.private.json"
READY = "a2_successor_budget_training_plan_ready"
COMPLETE = "a2_successor_budget_choices_sealed"
INCOMPLETE = "a2_successor_budget_choices_sealed_with_unavailable_arms"
BASELINE_LOSS_TOLERANCE = 1e-10
UNAVAILABLE = {"source_arm_unavailable", "transform_unavailable", "fit_or_sampling_failed", "fit_not_converged"}
OWNER_STATEMENT = (
    "Approve the fixed training-only design and reporting plan. The two original final outings have already "
    "been scored. Their residuals and scores were excluded from fitting, configuring and selecting policies "
    "for this study. The five successor outings' residuals and observed planner outcomes remain unseen and "
    "did not inform this design. The primary descriptive comparison is one-state AR and intact empirical "
    "windows at one calibration outing. All arms and budgets will be reported."
)
PROTOCOL = {
    "revision": "a2-successor-matched-whole-outing-selection-v2",
    "budget_sizes": list(budget.BUDGETS), "selector_roster": list(roster.ROSTER),
    "sample_draws": budget.DRAWS, "prefix_draws": budget.PREFIX, "sampling_seed": budget.SEED,
    "historical_design": budget.PROTOCOL["candidate_design"],
    "historical_replay": {"selection": "exact_full_and_prefix_candidate_indices",
                          "absolute_and_relative_loss_tolerance": BASELINE_LOSS_TOLERANCE,
                          "intact_windows_draw_digest": "required", "one_state_ar_draw_digest": "reported"},
    "training": "fit_transforms_and_laws_from_subset_labels_only_preserving_all_native_resets",
    "one_state_ar": ONE_STATE_CONFIGURATION, "frozen_cap_ar": CONFIGS["frozen_cap_ar"].to_dict(),
    "frozen_cap_restarts": RESTARTS, "flow": FLOW_CONFIGURATION, "flow_numerical_screen": FLOW_NUMERIC_SCREEN,
    "objective": budget.PROTOCOL["loss"], "tie_rule": budget.PROTOCOL["tie_rule"],
    "observed_reference": "intact_empirical_windows_selected_with_all_five_calibration_outings",
    "observed_relative_loss": "within_outing_mean_across_matched_subsets_divided_by_full_budget_reference_minus_one",
    "practical_margin": budget.MARGIN, "reporting_unit": "independent_physical_outing",
    "reporting_mode": "descriptive_five_outings",
    "uncertainty": "paired_outing_values_equal_outing_macro_range_and_leave_one_out_sensitivity",
    "observed_comparisons": {
        "primary_learned_arm": "one_state_ar", "primary_calibration_budget": 1,
        "same_budget_baseline": roster.REFERENCE,
        "secondary_learned_arms": ["unconditional_gaussian", "conditional_gaussian", "stationary_ar",
                                   "frozen_cap_ar", "unconditional_flow", "conditional_flow"],
        "baseline_and_control_arms": [roster.REFERENCE, "empirical", "zero_disturbance", roster.FIXED,
                                      "diagonal_gaussian", "stationary_ar_permuted", "one_state_ar_permuted",
                                      "frozen_cap_ar_time_shuffled", "empirical_windows_shuffled"],
        "reporting_rule": "report_every_arm_and_budget_with_no_substitution_for_primary",
    },
    "lower_budget_signal": "primary_mean_at_most_margin_and_same_budget_intact_windows_mean_above_margin",
    "primary_signal_requires": "all_five_outings_with_complete_matched_subset_and_reference_nominal_passes",
    "failure_rule": "retain_unavailable_arms_and_every_attempt_no_efficiency_claim_from_missing_pairs",
    "observed_outcomes_opened": False, "custody_authorized": False,
}


@dataclass
class Prepared:
    plan: dict
    inputs: object
    panel: pilot.Panel
    conditions: np.ndarray
    offsets: np.ndarray
    scorer: budget.CalibrationScorer
    catalogue: list[tuple[float, float]]
    historical_trials: list[dict]
    archive_history: dict
    held_raws: set[str]
    watched: dict
    output: Path
    source: dict


def _recheck(args, prepared):
    guarded._recheck(args, prepared.source, prepared.watched)
    identity = prepared.plan["identity"]
    holdout.published_plan(args["project"], identity["original_cohort_sha256"],
                           identity["successor_lock_sha256"], identity["successor_holdout_plan_sha256"])
    current = exposure_snapshot(Path(args["project"]).resolve(), prepared.archive_history,
                                prepared.held_raws, registry.ObjectStore())
    equal(current, prepared.plan["successor_exposure_review"], "successor_budget_exposure_changed")


def _prepare(args, pins, qualification_path, qualification_pin, lock_pin, holdout_plan_pin, historical_plan_path,
             historical_choices_path, historical_choices_pin) -> Prepared:
    inputs, output, verified, watched = historical._setup(args, {**pins, "check_runtime": a2_model_roster._check_runtime})
    project = original.metadata_path(args["project"])
    require(subprocess.run(["git", "-C", str(project), "check-ignore", "--no-index", "--quiet", str(output)],
                           capture_output=True).returncode == 0 or not output.is_relative_to(project),
            "successor_budget_results_must_be_private")
    source = verified.identity["source"]
    cohort_pin = verified.identity["held_cohort_sha256"]
    capture = holdout.published_plan(project, cohort_pin, lock_pin, holdout_plan_pin)
    lock_dir = project / holdout.LOCATION / cohort_pin
    registry.separate_output(output, [lock_dir, lock_dir.with_suffix(".sha256"), historical_plan_path,
                                      historical_choices_path, qualification_path])
    require(capture["original_experiment_sha256"] == inputs.experiment_sha256
            and capture["historical_registry_chain_sha256"][-1] == verified.experiment_registry_sha256,
            "successor_budget_lock_development_lineage")
    donors = [spec.outing_id for spec in inputs.calibration]
    memberships = budget.memberships(donors)
    calibration = capture["calibration"]
    require(calibration["donor_outings"] == sorted(donors)
            and calibration["subsets"] == [list(row) for row in memberships]
            and calibration["consulted_audit_outing"] == inputs.outer_held,
            "successor_budget_lock_calibration_memberships")
    held = capture["outings"]
    held_ids = [row["outing_id"] for row in held]
    held_raws = {row["raw_sha256"] for row in held}
    require(len(held) == len(set(held_ids)) == len(held_raws) == 5
            and all(row["cohort_role"] == "final_test" for row in held)
            and not held_raws.intersection(row["raw_sha256"] for row in verified.experiment_registry["records"])
            and not set(held_ids).intersection(donors + [inputs.outer_held, inputs.audit_outing.outing_id]),
            "successor_budget_locked_evaluation_roster")
    exposure = exposure_snapshot(project, verified.experiment_registry, held_raws, registry.ObjectStore())
    historical_plan_pin = calibration["historical_plan_sha256"]
    old_plan = pinned(historical_plan_path, historical_plan_pin, watched)
    old_choices = pinned(historical_choices_path, historical_choices_pin, watched)
    require(old_choices["status"] == historical.FROZEN and old_choices["plan_sha256"] == historical_plan_pin
            and old_choices["held_outcomes_opened"] is False and old_choices["native_choice_parity"]["passed"] is True,
            "successor_budget_historical_training_choices")
    equal(old_choices["identity"], old_plan["identity"], "successor_budget_historical_choice_identity")
    equal(old_plan["protocol"], budget.PROTOCOL, "successor_budget_historical_protocol")
    equal([row["calibration_outings"] for row in old_choices["trials"]], memberships, "successor_budget_historical_trials")
    _require_replayable_arms(old_choices["trials"], len(old_plan["catalogue"]))
    for key in ("original_experiment_sha256", "stage2_landscape_sha256", "held_cohort_sha256", "solver_versions"):
        equal(old_plan["identity"][key], verified.identity[key], "successor_budget_historical_identity")

    marker = pinned(inputs.protected[0] / "experiment.json", inputs.experiment_sha256, watched)
    qualification_path = original.metadata_path(qualification_path)
    watched[qualification_path] = file_state(qualification_path)
    variant = load_qualified_variant(qualification_path, qualification_pin, marker, inputs.experiment_sha256,
                                     verified.accepted, verified.accepted.runtime_versions)
    rows = roster.roster(variant.admission)
    panel, _, conditions, offsets = historical._queries(inputs, verified.accepted, watched)
    scorer = budget.CalibrationScorer(panel, conditions, offsets)
    catalogue = budget.feasible_catalogue(scorer.gate)
    replay = historical._plan(panel, catalogue, scorer, inputs, verified.identity, held_ids)
    for field in ("contexts", "catalogue", "donor_geometry_sha256", "nominal_anchor_by_query_outing", "rejected_contexts"):
        equal(replay[field], old_plan[field], "successor_budget_historical_panel_" + field)
    require(len(catalogue) == calibration["catalogue_count"] and len(panel.contexts) == calibration["context_count"]
            and replay["development_query_outings"] == calibration["query_outings"],
            "successor_budget_lock_shared_panel")
    source_without_commit = {name: item for name, item in source.items() if name != "consumer_git_commit"}
    identity = {**verified.identity, "source": source_without_commit, "successor_lock_sha256": lock_pin,
                "successor_holdout_plan_sha256": holdout_plan_pin, "original_cohort_sha256": cohort_pin,
                "historical_budget_plan_sha256": historical_plan_pin, "historical_choices_sha256": historical_choices_pin,
                "qualification_zip_sha256": qualification_pin, "qualification_plan_sha256": variant.plan_sha256}
    subsets = [{**pilot.training_counts({spec.outing_id: spec.offsets for spec in inputs.calibration}, members),
                "subset_index": index, "budget": len(members)} for index, members in enumerate(memberships, start=1)]
    plan = {"status": READY, "protocol": PROTOCOL, "identity": identity, "owner_statement": OWNER_STATEMENT,
            "locked_evaluation_outings": held_ids, "excluded_consumed_outings": sorted(capture["consumed_holdouts"]["outings"]),
            "successor_exposure_review": exposure, "model_roster": rows,
            "historical_panel": {field: replay[field] for field in
                                 ("contexts", "catalogue", "donor_geometry_sha256", "nominal_anchor_by_query_outing")},
            "calibration_subsets": subsets, "fit_authorized": False, "calibration_labels_decoded": False}
    prepared = Prepared(plan, inputs, panel, conditions, offsets, scorer, catalogue, old_choices["trials"],
                        verified.experiment_registry, held_raws, watched, output, source)
    _recheck(args, prepared)
    return prepared


def prepare(**kwargs):
    prepared = _prepare(**kwargs)
    prepared.output.mkdir(mode=0o700, exist_ok=False)
    write(prepared.output / PLAN, prepared.plan)
    return prepared.plan


def _require_replayable_arms(trials, catalogue_count):
    """Reject historical receipts without both complete replay baselines before fitting."""
    for row in trials:
        for name in budget.ARMS:
            sampling = row["sampling"].get(name, {})
            choice = row["choices"].get(name, {})
            require(sampling.get("status") == "sampled" and choice.get("status") == "selected",
                    "successor_budget_historical_arms_available")
            digest(sampling.get("draw_sha256"))
            losses = np.asarray(choice.get("losses_by_candidate_full_and_prefix"), dtype=float)
            require(losses.shape == (catalogue_count, 2) and np.isfinite(losses).all()
                    and all(type(choice.get(key)) is int and 0 <= choice[key] < catalogue_count
                            for key in ("candidate", "prefix_candidate")), "successor_budget_historical_arms_replay_fields")


def _historical_parity(old, records, choices):
    """Check that the two archived budget arms survive the all-model expansion."""
    proof = {}
    for name in budget.ARMS:
        require(records[name]["status"] == "sampled", "successor_budget_historical_sampling_" + name)
        draw_match = digest(records[name]["draw_sha256"]) == digest(old["sampling"][name]["draw_sha256"])
        require((name != roster.REFERENCE or draw_match)
                and choices[name]["candidate"] == old["choices"][name]["candidate"]
                and choices[name]["prefix_candidate"] == old["choices"][name]["prefix_candidate"],
                "successor_budget_historical_policy_parity_" + name)
        expected = np.asarray(old["choices"][name]["losses_by_candidate_full_and_prefix"])
        actual = np.asarray(choices[name]["losses_by_candidate_full_and_prefix"])
        require(actual.shape == expected.shape and np.allclose(
            actual, expected, rtol=BASELINE_LOSS_TOLERANCE, atol=BASELINE_LOSS_TOLERANCE),
                "successor_budget_historical_loss_parity_" + name)
        proof[name] = {"draw_sha256_matches": draw_match,
                       "maximum_loss_absolute_difference": float(np.max(np.abs(actual - expected)))}
    return proof


def _select_trial(prepared, subset, old, banks, sampling, native_gate):
    started = perf_counter()
    selections = budget.select_calibration(prepared.scorer, prepared.catalogue, banks, native_gate)
    parity = _historical_parity(old, sampling, selections)
    policies = {}
    for arm, row in prepared.plan["model_roster"].items():
        if arm in selections:
            policies[arm] = selections[arm]
        elif arm in sampling:
            require(sampling[arm]["status"] in UNAVAILABLE, "successor_budget_unavailable_status")
            policies[arm] = {"status": sampling[arm]["status"]}
        else:
            policies[arm] = row
    return {**subset, "calibration_outings": subset["outing_ids"], "sampling": sampling, "choices": policies,
            "scoring_seconds": perf_counter() - started, "historical_two_arm_parity": parity}


def select(*, approved_plan_sha256, **kwargs):
    args = kwargs["args"]
    output = original.metadata_path(args["output"])
    saved, _ = original.pinned_json(output / PLAN, approved_plan_sha256)
    require({path.name for path in output.iterdir()} == {PLAN}, "successor_budget_preserve_attempt")
    with project_lock(args["project"]):
        prepared = _prepare(**kwargs)
        equal(prepared.plan, saved, "successor_budget_approved_plan_changed")
        require({path.name for path in output.iterdir()} == {PLAN}
                and original.sha(output / PLAN) == approved_plan_sha256, "successor_budget_preserve_attempt")
        project = Path(args["project"]).resolve()
        ledger = project / "data/catalog/private/a2_successor_budget_attempts"
        require(ledger.resolve() == ledger, "successor_budget_private_ledger")
        ledger.mkdir(mode=0o700, exist_ok=True)
        binding = prepared.plan["identity"]
        claim_key = value_sha256({"successor_lock_sha256": binding["successor_lock_sha256"], "protocol": PROTOCOL})
        claim = {"approved_plan_sha256": approved_plan_sha256, "successor_lock_sha256": binding["successor_lock_sha256"],
                 "status": "claimed_preserve_attempt", "owner_statement": OWNER_STATEMENT, "source": prepared.source}
        write(ledger / f"{claim_key}.private.json", claim)
        index, phase, trials = None, "preserve_authorization", []
        try:
            write(output / "training_claim.private.json", claim)
            root = output / "subsets.private"
            root.mkdir(mode=0o700)
            blocks = historical._labels(prepared.inputs, prepared.watched)
            packed = historical._packed_contexts(prepared.panel, prepared.offsets)

            @lru_cache(maxsize=None)
            def native_gate(candidate):
                config = native_config(prepared.catalogue[candidate])
                return not budget.native_nominal(packed, prepared.conditions[:, 0], config, prepared.scorer.anchor)["failures"]

            started = perf_counter()
            for subset, old in zip(prepared.plan["calibration_subsets"], prepared.historical_trials):
                index = subset["subset_index"]
                phase = "fit_and_sample"
                print(f"Calibration subset {index} of {len(prepared.historical_trials)}, budget {subset['budget']}.", flush=True)
                directory = root / f"{index:02d}"
                directory.mkdir(mode=0o700)
                sampling, banks = fit_banks(blocks, subset["outing_ids"], prepared.panel, prepared.conditions,
                                            prepared.offsets, directory, index)
                write(directory / "sampling.private.json", sampling)
                phase = "select_and_verify"
                trial = _select_trial(prepared, subset, old, banks, sampling, native_gate)
                proof = historical._native_calibration_parity([trial], {(index, k): v for k, v in banks.items()}, packed,
                                                             prepared.conditions[:, 0], prepared.scorer.anchor, prepared.catalogue)
                require(proof["choices_checked"] == len(banks), "successor_budget_native_coverage")
                trial["native_parity"] = proof
                write(directory / "choices.private.json", trial)
                trials.append(trial)
            phase = "seal_choices"
            _recheck(args, prepared)
            require(original.sha(output / PLAN) == approved_plan_sha256, "successor_budget_plan_changed")
            missing = [{"subset_index": trial["subset_index"], "arm": name, "status": trial["choices"][name]["status"]}
                       for trial in trials for name in roster.SELECTORS if trial["choices"][name]["status"] != "selected"]
            result = {"status": INCOMPLETE if missing else COMPLETE, "protocol": PROTOCOL, "identity": binding,
                      "approved_plan_sha256": approved_plan_sha256, "model_roster": prepared.plan["model_roster"],
                      "catalogue_sha256": value_sha256(prepared.catalogue), "calibration_trials": trials,
                      "unavailable_selector_trials": missing, "observed_outcomes_opened": False,
                      "custody_authorized": False, "wall_seconds": perf_counter() - started}
            write(output / CHOICES, result)
            return result
        except (Exception, KeyboardInterrupt) as error:
            write(output / "selection_failure.private.json",
                  {"phase": phase, "subset_index": index, "completed_subsets": len(trials),
                   "error_type": type(error).__name__, "detail_private": str(error)})
            raise
