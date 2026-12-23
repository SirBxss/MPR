"""Compare the two frozen intact-window policies on the locked held roster."""

from dataclasses import dataclass, replace
import os
from pathlib import Path
import stat
from statistics import fmean

from ..domain import a2_budget_pilot as pilot, a2_matched_budget as policy, planner_parameter_selection as a2
from ..domain.a2_joint_dynamics import BOUNDS, native_config
from ..domain.artifact_registry import keys, require
from ..io import a2_budget_pilot as reader, a2_matched_budget as evidence, artifact_registry as registry
from ..io import development_experiment as original
from ..io.numeric_export_inputs import equal
from ..io.recording_ingestion import file_state
from . import a2_blind_handoff as blind
from . import a2_budget_pilot as guarded, a2_joint_weights as joint, a2_matched_budget as budget
from .a2_blind_handoff import CHOICES_TREE
from .development_experiment import project_lock
from .locked_development_export import write

REVISION = "a2-held-intact-window-policy-comparison-v1"
PLAN = "held_planner_comparison_plan.private.json"
RESULT = "held_planner_comparison_result.private.json"
READY = "a2_held_planner_comparison_ready"
COMPLETE = "a2_held_planner_comparison_complete"
BUDGET_RUNTIME = "44c0dd02af0a5630bd93243d50195b4299340643e00f435b5efc1e723fed3d51"
CAPTURE_TREE = "40bbe4e271b941fde814e24855454a9feeb121ea"
CAPTURE_RUNTIME = "a94afcd0efd6faec82c89bec40e677101a19c9651ef8654e732e0eb4dae95b0a"
OUTING_RECEIPT = "held_planner_comparison_outing_{}.private.json"
ARM = "empirical_windows"
POLICIES = ("stage1_rate", "stage2_joint")
PROTOCOL = {
    "revision": REVISION,
    "policies": list(POLICIES),
    "calibration_sampler": ARM,
    "held_roster": "all_frozen_final_test_roles",
    "maximum_sequences_per_outing": a2.CONTEXTS_PER_OUTING,
    "sequence_selection": a2.PROTOCOL["context_selection"],
    "recovery_tasks": a2.PROTOCOL["initial_tasks"],
    "loss": a2.PROTOCOL["loss"],
    "nominal_limits": policy.PROTOCOL["nominal_limits"],
    "nominal_tracking_allowance": policy.PROTOCOL["nominal_tracking_allowance"],
    "relative_difference": "100_times_joint_minus_rate_divided_by_rate_with_equal_outing_mean",
    "reporting_mode": "descriptive",
}


@dataclass(frozen=True)
class Prepared:
    plan: dict
    holdings: tuple[evidence.HeldArchive, ...]
    watched: dict


def _policies(verified: evidence.DevelopmentEvidence, pins: dict, stage1_sha256: str, watched: dict) -> dict:
    """Recover the compared policies from the sealed development receipts."""
    stage2 = verified.stage2
    require(stage2["identity"]["stage1_landscape_sha256"] == stage1_sha256,
            "held_comparison_stage1_landscape_pin")
    directory = original.metadata_path(pins["stage2_directory"])
    predecessor = evidence.pinned(directory / joint.SLICE, stage2["stage1_slice_sha256"], watched)
    parity = evidence.pinned(directory / joint.NATIVE_PARITY, stage2["selected_native_parity_sha256"], watched)
    evaluation = evidence.pinned(directory / joint.EVALUATION, pins["stage2_evaluation_sha256"], watched)
    choice = stage2["landscape"]["choices"][ARM]
    pair = evaluation["comparisons"][ARM]
    require(predecessor["passed"] is True and predecessor["exact_native_search_replay"] is True
            and parity["passed"] is True and evaluation["stage1_native_evaluation_exact_replay"] is True,
            "held_comparison_development_parity_required")
    equal(predecessor["choices_log2"][ARM], choice["stage1_log2"], "held_comparison_stage1_slice")
    require(any(check["log2"] == choice["selected_log2"] and check["feasible"] is True
                for check in parity["checks"]), "held_comparison_selected_native_feasibility")
    equal(choice["weights"], pair["joint_weights"], "held_comparison_stage2_selected_weights")

    policies = {}
    for label, recorded, coordinates in zip(POLICIES, ("stage1", "joint"),
                                            (choice["stage1_log2"], choice["selected_log2"])):
        require(type(coordinates) is list and len(coordinates) == 2
                and all(type(x) in (float, int) and lo <= x <= hi for x, (lo, hi) in zip(coordinates, BOUNDS)),
                "held_comparison_policy_coordinates")
        equal(coordinates, pair[f"{recorded}_log2"], "held_comparison_development_policy_identity")
        config = native_config(tuple(coordinates))
        weights = [config.weight_curvature, config.weight_curvature_rate]
        equal(weights, pair[f"{recorded}_weights"], "held_comparison_native_weight_identity")
        policies[label] = {"log2": coordinates, "weights": weights}
    require(policies[POLICIES[0]]["log2"][0] == 0., "held_comparison_rate_only_policy")
    return policies


def _guard_output(args: dict, output: Path, held_manifest: Path, pins: dict) -> None:
    protected = [original.metadata_path(args[key]) for key in ("source", "project", "output", "experiment")]
    protected.extend(original.metadata_path(pins[key]) for key in ("stage2_directory", "selection_zip"))
    protected.append(original.metadata_path(held_manifest).parent)
    registry.separate_output(output, protected)


def _require_current_history(project: Path, latest: dict, watched: dict) -> None:
    """Check current catalog snapshots using metadata only."""
    inherited = {registry.canonical(event) for event in latest["events"]}
    for marker in sorted((project / "data/catalog/private").rglob("registry.json")):
        path = original.metadata_path(marker)
        state = file_state(path)
        snapshot, _, _ = registry.read_json(path)
        require(all(registry.canonical(event) in inherited for event in snapshot["events"]),
                "held_comparison_handoff_omits_current_registry_history")
        require(watched.get(path, state) == state, "held_comparison_registry_changed")
        watched[path] = state


def _capture_provenance(manifest_path: Path, manifest: dict, identity: dict, choice_sha256: str,
                        exposure: dict, watched: dict) -> tuple[dict, dict]:
    """Verify the reviewed exporter claim, its plan and the recorded approval."""
    directory = manifest_path.parent
    path = original.metadata_path(directory / blind.CLAIM)
    watched[path] = file_state(path)
    claim, _, _ = registry.read_json(path)
    expected = {"revision": blind.REVISION, "choice_sha256": choice_sha256,
                "cohort_sha256": identity["held_cohort_sha256"],
                "checked_registry_sha256": exposure["checked_registry_sha256"]}
    keys(claim, {*expected, "source", "approved_plan_sha256", "custody_attestation_sha256"})
    equal({key: claim[key] for key in expected}, expected, "held_comparison_capture_claim_identity")
    source = claim["source"]
    require(source["consumer_git_tree"] == CAPTURE_TREE and source["consumer_runtime_source_sha256"] == CAPTURE_RUNTIME
            and source["consumer_runtime_versions"] == identity["source"]["consumer_runtime_versions"],
            "held_comparison_reviewed_capture_producer")
    approved_plan = evidence.pinned(directory / blind.PLAN, claim["approved_plan_sha256"], watched)
    expected_plan = {**expected, "source": source, "experiment_sha256": identity["original_experiment_sha256"],
                     "registry_descendants": manifest["registry_descendants"]}
    equal({key: approved_plan[key] for key in expected_plan}, expected_plan, "held_comparison_capture_plan_identity")
    facts, _ = blind._approved_custody(directory / blind.CUSTODY_RECORD, claim["custody_attestation_sha256"],
                                        claim["approved_plan_sha256"], watched)
    equal(facts, manifest["attestations"], "held_comparison_capture_custody_attestations")
    recordings = {row["outing_id"]: row for row in approved_plan["recordings"]}
    require(len(recordings) == len(approved_plan["recordings"])
            and set(recordings) == {row["outing_id"] for row in manifest["outings"]},
            "held_comparison_capture_plan_roster")
    return claim, recordings


def _prepare(*, output: Path, choice_sha256: str, held_manifest: Path, held_manifest_sha256: str,
             stage1_sha256: str, pins: dict, args: dict) -> Prepared:
    for name in (budget.EVALUATION, budget.EVALUATION_CLAIM):
        require(not os.path.lexists(original.metadata_path(args["output"]) / name),
                "held_comparison_shared_evaluation_already_claimed")
    inputs, study, verified, watched = budget._setup(args, pins)
    sealed = evidence.pinned(study / budget.CHOICES, choice_sha256, watched)
    predecessor = sealed["identity"]["source"]
    require(predecessor["consumer_git_tree"] == CHOICES_TREE
            and predecessor["consumer_runtime_source_sha256"] == BUDGET_RUNTIME
            and predecessor["consumer_runtime_versions"] == verified.identity["source"]["consumer_runtime_versions"],
            "held_comparison_budget_producer")
    # Validate the prior seal with its recorded producer identity. The
    # current evaluator source is verified separately by the source guard.
    historical = replace(verified, identity={**verified.identity, "source": predecessor})
    _, budget_plan, _ = budget._frozen(inputs, study, historical, choice_sha256, watched)
    policies = _policies(verified, pins, stage1_sha256, watched)

    manifest_path = original.metadata_path(held_manifest)
    holdings, exposure = evidence.held_archives(verified.held_cohort_path, manifest_path, held_manifest_sha256,
                                                verified, output, watched)
    equal(budget._roster_summary(row.spec.outing_id for row in holdings), budget_plan["held_roster"],
          "held_comparison_roster_changed")
    manifest = evidence.pinned(manifest_path, held_manifest_sha256, watched)
    entries = {entry["outing_id"]: entry for entry in manifest["outings"]}
    latest = verified.experiment_registry
    if manifest["registry_descendants"]:
        checkpoint = manifest["registry_descendants"][-1]
        latest = evidence.pinned(original.resolve(manifest_path.parent, checkpoint["path"]), checkpoint["sha256"], watched)
    _require_current_history(original.metadata_path(args["project"]), latest, watched)

    capture_claim, recordings = _capture_provenance(manifest_path, manifest, verified.identity, choice_sha256, exposure, watched)
    support = {}
    for held in holdings:
        spec = held.spec
        entry = entries[spec.outing_id]
        receipt = evidence.pinned(manifest_path.parent / spec.outing_id / "producer_receipt.private.json",
                                  spec.archive_sha256, watched)
        equal({key: receipt.get(key) for key in capture_claim}, capture_claim, "held_comparison_producer_custody_binding")
        planned_raw = recordings[spec.outing_id]
        equal(entry["raw_sha256_by_recording"], {planned_raw["recording_id"]: planned_raw["raw_sha256"]},
              "held_comparison_capture_plan_raw_binding")
        equal(receipt["predecessor_sha256"], planned_raw["predecessor_sha256"], "held_comparison_capture_predecessor")
        equal(receipt["archive"], {key: value for key, value in entry.items() if key != "producer_receipt_sha256"},
              "held_comparison_producer_archive_binding")
        eligible = receipt["eligible_sequences"]
        require(receipt["outing_id"] == spec.outing_id and receipt["raw_hash_verified"] is True
                and receipt["preserved_readiness_matched"] is True and receipt["conditioned_profile_count"] == spec.row_count
                and type(eligible) is int and 0 < eligible <= len(spec.offsets) - 1,
                "held_comparison_producer_support")
        watched[spec.archive] = file_state(spec.archive)
        support[spec.outing_id] = {"eligible_sequences": eligible, "conditioned_rows": spec.row_count,
                                   "numeric_sha256": spec.numeric_sha256,
                                   "producer_receipt_sha256": spec.archive_sha256}
    plan = {"status": READY, "protocol": PROTOCOL, "identity": verified.identity,
            "budget_choice_sha256": choice_sha256, "stage1_landscape_sha256": stage1_sha256,
            "held_manifest_sha256": held_manifest_sha256, "exposure_registry": exposure,
            "capture_claim": capture_claim, "policies": policies, "support": support, "held_outcomes_opened": False}
    guarded._recheck(args, plan["identity"]["source"], watched)
    return Prepared(plan, holdings, watched)


def plan(*, comparison_dir: Path, args: dict, pins: dict, **inputs) -> dict:
    """Seal the comparison from receipts and row metadata."""
    output = original.metadata_path(comparison_dir)
    _guard_output(args, output, inputs["held_manifest"], pins)
    with project_lock(original.metadata_path(args["project"])):
        prepared = _prepare(output=output, args=args, pins=pins, **inputs)
        if output.is_dir():
            saved = evidence.pinned(output / PLAN, original.sha(output / PLAN), prepared.watched)
            equal(saved, prepared.plan, "held_comparison_existing_plan_changed")
        else:
            output.mkdir(mode=0o700)
            write(output / PLAN, prepared.plan)
        return prepared.plan


def score(*, comparison_dir: Path, args: dict, pins: dict, approved_plan_sha256: str, **inputs) -> dict:
    """Claim the single evaluation, then score both policies on paired contexts."""
    output = original.metadata_path(comparison_dir)
    _guard_output(args, output, inputs["held_manifest"], pins)
    require(stat.S_IMODE(output.stat().st_mode) == 0o700, "held_comparison_private_plan_directory")
    require(not any(os.path.lexists(output / name) for name in (RESULT, budget.AFTER_CLAIM_FAILURE)),
            "held_comparison_scoring_already_attempted")
    approved_path = output / PLAN
    approved_state = file_state(approved_path)
    approved = evidence.pinned(approved_path, approved_plan_sha256, {})
    phase = "approved_metadata_plan"
    claimed = False
    rows = {}
    try:
        with project_lock(original.metadata_path(args["project"])):
            prepared = _prepare(output=output, args=args, pins=pins, **inputs)
            equal(approved, prepared.plan, "held_comparison_approved_plan_changed")
            prepared.watched[approved_path] = approved_state
            guarded._recheck(args, approved["identity"]["source"], prepared.watched)
            phase = "exclusive_evaluation_claim"
            write(original.metadata_path(args["output"]) / budget.EVALUATION_CLAIM,
                  {"protocol": PROTOCOL, "approved_plan_sha256": approved_plan_sha256,
                   "budget_choice_sha256": approved["budget_choice_sha256"],
                   "held_manifest_sha256": approved["held_manifest_sha256"],
                   "held_cohort_sha256": approved["identity"]["held_cohort_sha256"],
                   "custody_attestation_sha256": approved["capture_claim"]["custody_attestation_sha256"],
                   "exposure_registry": approved["exposure_registry"]})
            claimed = True
            phase = "paired_observed_scoring"
            weights = {name: row["log2"] for name, row in approved["policies"].items()}
            for held in prepared.holdings:
                spec = held.spec
                block, state = reader.open_accepted_outing(spec, labels=True)
                require(prepared.watched[spec.archive] == state, "held_comparison_archive_changed")
                require(set(block.archive.arrays["recording_id"].tolist()) <= held.recording_ids,
                        "held_comparison_payload_recording_mapping")
                eligible = policy.scenarios(spec, block.x)
                require(len(eligible) == approved["support"][spec.outing_id]["eligible_sequences"],
                        "held_comparison_eligible_sequence_count_changed")
                contexts = pilot.spread(eligible, a2.CONTEXTS_PER_OUTING)
                losses = policy.observed_outing(block.y, block.x[:, 0], contexts, weights)
                rate, joint_loss = (losses[label]["observed"]["loss"] for label in POLICIES)
                rows[spec.outing_id] = {"eligible_sequences": len(eligible), "selected_sequences": [s.record() for s in contexts],
                                        "policies": losses, "joint_minus_rate_loss": joint_loss - rate,
                                        "joint_minus_rate_percent": 100 * (joint_loss - rate) / rate}
                write(output / OUTING_RECEIPT.format(spec.outing_id),
                      {"outing_id": spec.outing_id, "approved_plan_sha256": approved_plan_sha256,
                       **rows[spec.outing_id]})
            guarded._recheck(args, approved["identity"]["source"], prepared.watched)
            report = {"status": COMPLETE, "scope": "descriptive_locked_outing_comparison", "protocol": PROTOCOL,
                      "approved_plan_sha256": approved_plan_sha256, "held_manifest_sha256": approved["held_manifest_sha256"],
                      "policies": approved["policies"], "outings": rows,
                      "equal_outing_mean_joint_minus_rate_percent": fmean(row["joint_minus_rate_percent"] for row in rows.values()),
                      "all_nominal_gates_pass": all(not p["nominal"]["failures"] for row in rows.values()
                                                    for p in row["policies"].values())}
            write(output / RESULT, report)
            return report
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        budget._record_evaluation_failure(output, claimed, {"phase": phase, "error_type": type(error).__name__,
                                                            "message": str(error), "completed_outings": rows,
                                                            "approved_plan_sha256": approved_plan_sha256})
        raise
