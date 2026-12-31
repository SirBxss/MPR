"""Verify the sealed training choices without re-opening training archives."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

from ..domain import a2_matched_budget as budget, a2_model_roster as roster
from ..domain.artifact_registry import digest, require
from . import a2_budget_pilot as reader, development_experiment as experiment
from .a2_matched_budget import pinned
from .numeric_export_inputs import equal
from ..workflows import a2_successor_budget as selection

CHOICES_TREE = "a50aafa34fc75988609f9b2e3564ebcd139ee30e"
CHOICES_RUNTIME = "1d4f66d578db1653b1edc2a2c0a6a798af0c4ff731522e82f17cb4ff788224e0"


@dataclass(frozen=True)
class Choices:
    identity: dict
    roster: dict
    trials: list[dict]
    points: dict
    unavailable: list[dict]


def _trial(trial, subset, rows, catalogue, points) -> list[dict]:
    equal({key: trial[key] for key in subset}, subset, "successor_observed_trial_subset")
    equal(trial["calibration_outings"], subset["outing_ids"], "successor_observed_trial_donors")
    require(set(trial["choices"]) == set(rows) and set(trial["sampling"]) == set(roster.SELECTORS),
            "successor_observed_trial_roster")
    checked, missing = [], []
    for arm, choice in trial["choices"].items():
        if arm not in roster.SELECTORS:
            equal(choice, rows[arm], "successor_observed_fixed_or_unadmitted_row")
            continue
        status = choice["status"]
        record = trial["sampling"][arm]
        if status != "selected":
            require(status in selection.UNAVAILABLE and status == record["status"] and arm not in budget.ARMS,
                    "successor_observed_unavailable_selector")
            missing.append({"subset_index": subset["subset_index"], "arm": arm, "status": status})
            continue
        require(record["status"] == "sampled", "successor_observed_selected_without_sampling")
        digest(record["draw_sha256"])
        candidate, prefix = choice["candidate"], choice["prefix_candidate"]
        require(all(type(i) is int and 0 <= i < len(catalogue) for i in (candidate, prefix))
                and choice["prefix_agrees"] is (candidate == prefix), "successor_observed_candidate_index")
        equal(choice["coordinates"], catalogue[candidate], "successor_observed_candidate_coordinates")
        points[str(candidate)] = catalogue[candidate]
        checked.append([subset["subset_index"], arm, candidate, prefix])
    native = trial["native_parity"]
    require(native["passed"] is True and native["choices_checked"] == len(checked)
            and native["additional_distinct_prefix_choices_checked"] == sum(row[2] != row[3] for row in checked),
            "successor_observed_native_parity_coverage")
    equal(native["checked_choices"], sorted(checked), "successor_observed_native_choice_binding")
    historical = trial["historical_two_arm_parity"]
    require(set(historical) == set(budget.ARMS) and historical[roster.REFERENCE]["draw_sha256_matches"] is True,
            "successor_observed_historical_parity")
    return missing


def load(project: Path, run: Path, choice_pin: str, plan_pin: str, capture: dict,
         lock_pin: str, capture_pin: str, watched: dict) -> Choices:
    run = experiment.metadata_path(run)
    chosen = pinned(run / selection.CHOICES, choice_pin, watched)
    plan = pinned(run / selection.PLAN, plan_pin, watched)
    equal(plan["protocol"], selection.PROTOCOL, "successor_observed_selection_protocol")
    equal(chosen["protocol"], plan["protocol"], "successor_observed_seal_protocol")
    identity = chosen["identity"]
    require(chosen["approved_plan_sha256"] == plan_pin and chosen["observed_outcomes_opened"] is False
            and chosen["custody_authorized"] is False and plan["status"] == selection.READY
            and plan["owner_statement"] == selection.OWNER_STATEMENT and plan["calibration_labels_decoded"] is False,
            "successor_observed_selection_seal_scope")
    equal(identity, plan["identity"], "successor_observed_plan_identity")
    for key, pin in (("original_cohort_sha256", capture["original_cohort_sha256"]),
                     ("original_experiment_sha256", capture["original_experiment_sha256"]),
                     ("successor_lock_sha256", lock_pin), ("successor_holdout_plan_sha256", capture_pin),
                     ("historical_budget_plan_sha256", capture["calibration"]["historical_plan_sha256"])):
        require(identity[key] == pin, "successor_observed_seal_lock_binding")
    producer = identity["source"]
    require(producer["consumer_git_tree"] == CHOICES_TREE and producer["consumer_runtime_source_sha256"] == CHOICES_RUNTIME,
            "successor_observed_reviewed_selection_source")
    claim_path = run / "training_claim.private.json"
    claim_pin = experiment.sha(experiment.metadata_path(claim_path))
    claim = pinned(claim_path, claim_pin, watched)
    ledger_key = reader.value_sha256({"successor_lock_sha256": lock_pin, "protocol": selection.PROTOCOL})
    ledger = project / "data/catalog/private/a2_successor_budget_attempts" / f"{ledger_key}.private.json"
    pinned(ledger, claim_pin, watched)
    require(claim["status"] == "claimed_preserve_attempt" and claim["approved_plan_sha256"] == plan_pin
            and claim["successor_lock_sha256"] == lock_pin and claim["owner_statement"] == plan["owner_statement"],
            "successor_observed_training_claim")
    equal({key: value for key, value in claim["source"].items() if key != "consumer_git_commit"}, producer,
          "successor_observed_training_claim_source")
    equal(plan["locked_evaluation_outings"], [row["outing_id"] for row in capture["outings"]],
          "successor_observed_selection_held_roster")

    rows = chosen["model_roster"]
    equal(rows, plan["model_roster"], "successor_observed_model_plan_roster")
    require(set(rows) == set(roster.ROSTER), "successor_observed_model_roster")
    admission = {name: rows[name]["qualification"] for name in ("frozen_cap_ar", "two_state_aiohmm")}
    equal(rows, roster.roster(admission), "successor_observed_model_eligibility")
    catalogue = plan["historical_panel"]["catalogue"]
    require(len(catalogue) == capture["calibration"]["catalogue_count"]
            and all(len(point) == 2 and all(isfinite(x) for x in point) for point in catalogue)
            and len({tuple(point) for point in catalogue}) == len(catalogue)
            and reader.value_sha256(catalogue) == chosen["catalogue_sha256"], "successor_observed_sealed_catalogue")
    subsets, trials = plan["calibration_subsets"], chosen["calibration_trials"]
    memberships = budget.memberships(capture["calibration"]["donor_outings"])
    equal([row["outing_ids"] for row in subsets], memberships, "successor_observed_calibration_memberships")
    require(len(trials) == len(subsets) and all(row["subset_index"] == i and row["budget"] == len(group)
                for i, (row, group) in enumerate(zip(subsets, memberships), 1)), "successor_observed_trial_coverage")
    points, missing = {roster.FIXED: rows[roster.FIXED]["coordinates"]}, []
    for trial, subset in zip(trials, subsets):
        missing.extend(_trial(trial, subset, rows, catalogue, points))
    by_trial_arm = lambda row: (row["subset_index"], row["arm"])
    equal(sorted(chosen["unavailable_selector_trials"], key=by_trial_arm), sorted(missing, key=by_trial_arm),
          "successor_observed_trial_availability")
    require(chosen["status"] == (selection.INCOMPLETE if missing else selection.COMPLETE), "successor_observed_choice_status")
    return Choices(identity, rows, trials, points, missing)
