"""Pin the accepted development inputs and an independently locked held roster."""

from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
import re

from ..domain import a2_joint_weights as joint, generic_cohort as cohort, numeric_export as numeric
from ..domain.artifact_registry import MAX_EVENTS, REVISION as REGISTRY_REVISION, digest, keys, require
from . import a2_budget_pilot as reader, a2_continuous_rate as rate_io
from . import artifact_registry as registry, development_experiment as original
from .numeric_archive import reconstruct_sequences
from .numeric_export_inputs import equal
from .recording_ingestion import file_state

STAGE2_TREE = "2933149d0ed61eec1143b2171cb9a61713672336"
STAGE2_RUNTIME = "29eb594b4901f9b8baefc30aac4e1c48f03c202dd1e6f250ff88adf097a80922"
HELD_REVISION = "a2-independent-observed-handoff-v2"
ATTESTATIONS = {
    "independent_physical_outings_and_reference_quality_reviewed",
    "held_roles_locked_before_outcome_access",
    "observed_labels_unseen_by_calibration_and_optimizer_development",
    "matching_sensor_edp_rlmb_h100_residual_definition_and_original_resets",
    "registry_chain_complete_through_blind_handoff",
}
HELD_FIELDS = {"revision", "cohort_sha256", "target", "attestations", "registry_descendants", "outings"}
ARCHIVE_FIELDS = {"outing_id", "producer_receipt_sha256", "raw_sha256_by_recording", "numeric_path",
                  "numeric_sha256", "row_manifest_path", "row_manifest_sha256", "geometry_profile_count"}


def pinned(path: Path, sha256: str, watched: dict) -> dict:
    path = original.metadata_path(path)
    watched[path] = file_state(path)
    value, _ = original.pinned_json(path, sha256)
    return value


@dataclass(frozen=True)
class DevelopmentEvidence:
    accepted: rate_io.AcceptedGrid
    stage2: dict
    identity: dict
    held_cohort_path: Path
    experiment_registry_sha256: str
    experiment_registry: dict


@dataclass(frozen=True)
class HeldArchive:
    spec: reader.Outing
    recording_ids: frozenset[str]


def development_evidence(args, inputs, source, output, watched, *, selection_zip, selection_sha256,
                         stage2_directory, stage2_sha256, stage2_evaluation_sha256,
                         held_cohort_sha256=None, check_runtime=None) -> DevelopmentEvidence:
    from ..workflows import a2_continuous_rate as rate_workflow, a2_joint_weights as joint_workflow

    directory = original.metadata_path(stage2_directory)
    selection_zip = original.metadata_path(selection_zip)
    registry.separate_output(output, [directory, selection_zip])
    watched[selection_zip] = file_state(selection_zip)
    accepted = rate_io.accepted_grid(selection_zip, selection_sha256)
    if check_runtime is None:
        require(accepted.runtime_versions == source["consumer_runtime_versions"], "matched_budget_calibration_runtime")
    else:
        check_runtime(source["consumer_runtime_versions"], accepted.runtime_versions)
    stage2 = pinned(directory / joint_workflow.LANDSCAPE, stage2_sha256, watched)
    previous = stage2["identity"]
    producer = previous["source"]
    identity = rate_workflow._identity(args, source, selection_sha256, accepted)
    equal({k: previous[k] for k in identity if k != "source"},
          {k: v for k, v in identity.items() if k != "source"}, "matched_budget_stage2_development_identity")
    require(producer["consumer_git_tree"] == STAGE2_TREE and producer["consumer_runtime_source_sha256"] == STAGE2_RUNTIME
            and producer["consumer_runtime_versions"] == accepted.runtime_versions,
            "matched_budget_stage2_source")
    solver = {name: version(name) for name in ("casadi", "scipy")}
    require(solver == previous["solver_versions"], "matched_budget_stage2_solver_versions")
    require(stage2["status"] == joint_workflow.FROZEN and stage2["scope"] == joint.SCOPE
            and stage2["held_archive_opened"] is False and stage2["independent_draws_generated"] is False,
            "matched_budget_stage2_frozen")
    equal(stage2["protocol"], joint.PROTOCOL, "matched_budget_stage2_protocol")
    evaluation = pinned(directory / joint_workflow.EVALUATION, stage2_evaluation_sha256, watched)
    equal(evaluation["identity"], previous, "matched_budget_stage2_evaluation_identity")
    require(evaluation["status"] == joint_workflow.COMPLETE and evaluation["choice_sha256"] == stage2_sha256
            and evaluation["scope"] == joint.SCOPE and evaluation["held_archive_opened"] is False,
            "matched_budget_stage2_evaluation_required")

    folder = original.metadata_path(args["experiment"])
    marker = pinned(folder / "experiment.json", inputs.experiment_sha256, watched)
    request = pinned(folder / "request.json", marker["request_sha256"], watched)
    latest = inputs.protected[1]
    registry_pin = marker["latest_registry_sha256"]
    index = pinned(latest / "registry.json", registry_pin, watched)
    lock_pin = digest(held_cohort_sha256 or request["expected_cohort_sha256"])
    identity.update(solver_versions=solver, stage2_landscape_sha256=stage2_sha256,
                    stage2_evaluation_sha256=stage2_evaluation_sha256, held_cohort_sha256=lock_pin)
    original_cohort = original.resolve(original.metadata_path(args["project"]), request["cohort_directory"]) / "cohort.json"
    return DevelopmentEvidence(accepted, stage2, identity, original_cohort, registry_pin, index)


def _reserved_raws(index: dict) -> set[str]:
    return {row["raw_sha256"] for row in index["records"] if row["permanent_development_reservation"]
            or row["complete_publication_observed"] or row["linked_development_exclusion"]}


def _exposure_history(path: Path, descendants: list, evidence: DevelopmentEvidence,
                      output: Path, watched: dict) -> tuple[set[str], set[str], dict]:
    """Verify the custodian-pinned exposure snapshots without opening registry objects."""
    require(type(descendants) is list and len(descendants) <= MAX_EVENTS, "matched_budget_registry_chain")
    current = evidence.experiment_registry
    pins = [evidence.experiment_registry_sha256]
    blocked = _reserved_raws(current)
    for step in descendants:
        keys(step, {"path", "sha256"})
        child_pin = digest(step["sha256"])
        snapshot = original.resolve(path.parent, step["path"])
        require(snapshot.name == "registry.json" and child_pin not in pins, "matched_budget_registry_checkpoint")
        registry.separate_output(output, [snapshot.parent])
        child = pinned(snapshot, child_pin, watched)
        require(child["contract_revision"] == REGISTRY_REVISION and child["parent_registry_sha256"] == pins[-1]
                and type(child["events"]) is list and len(child["events"]) <= MAX_EVENTS
                and child["events"][:len(current["events"])] == current["events"]
                and type(child["objects_sha256"]) is list
                and set(current["objects_sha256"]) <= set(child["objects_sha256"]),
                "matched_budget_registry_descendant_history")
        blocked.update(_reserved_raws(child))
        current = child
        pins.append(child_pin)
    known_numeric = {event["files"]["numeric/residuals.npz"] for event in current["events"] if event["kind"] == "archive"}
    return blocked, known_numeric, {"experiment_registry_sha256": pins[0], "checked_registry_sha256": pins[-1],
                                    "descendant_registry_sha256": pins[1:]}


def held_roster(path: Path, sha256: str, evidence: DevelopmentEvidence, watched: dict) -> dict:
    """Use all final roles in the reviewed lock and reject known development links."""
    lock = pinned(path, sha256, watched)
    require(lock["contract_revision"] == cohort.REVISION and lock["status"] == "complete"
            and lock["roles_assigned"] is True and lock["cohort_lock_created"] is True,
            "matched_budget_approved_prospective_cohort_required")
    held = [row for row in lock["outings"] if row["cohort_role"] == "final_test"]
    require(bool(held) and len(held) == lock["required_final_count"], "matched_budget_exact_final_roster")
    blocked = _reserved_raws(evidence.experiment_registry)
    seen_raw, seen_sessions, seen_components = set(), set(), set()
    result = {}
    for row in sorted(held, key=lambda row: row["outing_id"]):
        oid, session = row["outing_id"], row["session_id_private"]
        raws = [digest(value) for value in row["raw_sha256"]]
        components = {digest(value) for value in row["possible_component_sha256"]}
        require(type(oid) is str and bool(re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", oid)) and oid not in result
                and type(session) is str and bool(session) and session not in seen_sessions
                and row["technically_eligible"] is True and row["linked_development_exclusion"] is False
                and bool(raws) and len(raws) == len(set(raws)) and bool(components), "matched_budget_final_role_identity")
        require(not blocked.intersection(raws), "matched_budget_held_development_overlap")
        require(not seen_raw.intersection(raws) and not seen_components.intersection(components),
                "matched_budget_held_outings_not_independent_units")
        seen_raw.update(raws)
        seen_sessions.add(session)
        seen_components.update(components)
        result[oid] = sorted(raws)
    return result


def _validate_rows(rows: dict, groups: dict, entry: dict) -> None:
    keys(rows, {"outing_id", "archive_sha256", "conditioned_profile_indices", "conditioned_sequence_offsets", *reader.IDENTITIES})
    require(rows["outing_id"] == entry["outing_id"] and rows["archive_sha256"] == entry["numeric_sha256"],
            "matched_budget_held_row_manifest_binding")
    indices = rows["conditioned_profile_indices"]
    count = entry["geometry_profile_count"]
    reasons = "matched_budget_held_row_support"
    require(type(count) is int and 3 <= len(indices) <= count <= numeric.MAX_EDP
            and all(type(index) is int and 0 <= index < count for index in indices)
            and all(b > a for a, b in zip(indices[:-1], indices[1:])), reasons)
    require(all(type(rows[name]) is list and len(rows[name]) == len(indices) for name in reader.IDENTITIES), reasons)
    require(set(rows["recording_id"]) <= set(groups), "matched_budget_held_recording_mapping")
    offsets = rows["conditioned_sequence_offsets"]
    require(len(offsets) >= 2 and offsets[0] == 0 and offsets[-1] == len(indices)
            and all(type(v) is int for v in offsets) and all(hi > lo for lo, hi in zip(offsets[:-1], offsets[1:])),
            "matched_budget_held_sequence_offsets")
    stamps = rows["estimate_source_time_ns_decimal"]
    require(all(type(t) is str and t.isascii() and t.isdecimal() and len(t) <= 19 for t in stamps), reasons)
    keys_for_reset = ("recording_id", "estimate_message_index", "pair_index")
    recon = [{**{name: rows[name][i] for name in keys_for_reset}, "estimate_source_time_ns_private": int(t)}
             for i, t in enumerate(stamps)]
    original_offsets, _ = reconstruct_sequences(recon)
    equal(offsets, original_offsets, "matched_budget_held_sequence_resets")


def held_archives(lock: Path, manifest_path: Path, manifest_sha256: str, evidence: DevelopmentEvidence,
                  output: Path, watched: dict) -> tuple[tuple[HeldArchive, ...], dict]:
    """Check custody and row metadata for every locked outing before any label read."""
    path = original.metadata_path(manifest_path)
    lock = original.metadata_path(lock)
    registry.separate_output(output, [path, lock])
    roster = held_roster(lock, evidence.identity["held_cohort_sha256"], evidence, watched)
    manifest = pinned(path, manifest_sha256, watched)
    keys(manifest, HELD_FIELDS)
    keys(manifest["attestations"], ATTESTATIONS)
    require(manifest["revision"] == HELD_REVISION and manifest["cohort_sha256"] == evidence.identity["held_cohort_sha256"]
            and manifest["target"] == original.PROTOCOL["target"]
            and all(value is True for value in manifest["attestations"].values()), "matched_budget_held_custody_required")
    blocked, known_numeric, exposure = _exposure_history(path, manifest["registry_descendants"], evidence, output, watched)
    require(not any(blocked.intersection(raws) for raws in roster.values()), "matched_budget_held_development_overlap")
    entries = manifest["outings"]
    require(type(entries) is list and len(entries) == len(roster), "matched_budget_held_archive_exact_coverage")
    archive_paths, numeric_hashes = set(), set()
    result = {}
    for entry in entries:
        keys(entry, ARCHIVE_FIELDS)
        oid = entry["outing_id"]
        groups = entry["raw_sha256_by_recording"]
        require(oid in roster and oid not in result and type(groups) is dict
                and sorted(groups.values()) == roster[oid], "matched_budget_held_roster_binding")
        digest(entry["producer_receipt_sha256"])
        numeric_pin = digest(entry["numeric_sha256"])
        archive = original.resolve(path.parent, entry["numeric_path"])
        rows_path = original.resolve(path.parent, entry["row_manifest_path"])
        registry.separate_output(output, [archive, rows_path])
        require(numeric_pin not in numeric_hashes and numeric_pin not in known_numeric
                and archive not in archive_paths and archive.is_file(), "matched_budget_held_numeric_identity")
        numeric_hashes.add(numeric_pin)
        archive_paths.add(archive)
        rows = pinned(rows_path, entry["row_manifest_sha256"], watched)
        _validate_rows(rows, groups, entry)
        spec = reader.Outing(oid, entry["producer_receipt_sha256"], archive, numeric_pin, entry["geometry_profile_count"], rows)
        result[oid] = HeldArchive(spec, frozenset(groups))
    require(set(result) == set(roster), "matched_budget_held_archive_exact_coverage")
    return tuple(result[oid] for oid in sorted(result)), exposure
