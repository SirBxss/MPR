"""Prepare observed residuals for the sealed matched-budget final roster."""

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import time

import numpy as np

from ..domain import a2_matched_budget as policy, numeric_export as numeric
from ..domain.artifact_registry import require
from ..io import a2_budget_pilot as reader, a2_matched_budget as handoff
from ..io import artifact_registry as registry, development_experiment as experiment, locked_development as locked
from ..io import recording_decode_check as decoder
from ..io.bounded_recording_readiness import ScientificSink
from ..io.numeric_archive import _npz
from ..io.numeric_export_inputs import equal, read_bytes, read_json
from ..io.numeric_residuals import NumericObserver, collect_candidates
from ..io.recording_ingestion import file_state, sha256_stream
from ..io.recording_inventory import read_inventory
from ..io.recording_readiness_resources import Observations, Workspace, check_configuration
from . import a2_matched_budget as evaluation, bounded_recording_readiness as bounded
from .development_experiment import project_lock, source_guard
from .locked_development_export import write
from .numeric_export import _checkpoint, _resources

REVISION = "a2-blind-archive-production-v1"
COHORT_SHA256 = "a4e381d27011c449f8c169d55f417c6ab1f6e2ff05a009aa07d2243c906daba0"
CHOICES_SHA256 = "09e217f4610367f65d3cbc3eef65367db25159979a08791df7113aa1637a044e"
CHOICES_TREE = "34109c4565a891edd693a86a36cb7667e22adb20"
OUTINGS = ("outing_010", "outing_018")
PLAN = "blind_export_plan.private.json"
CLAIM = "blind_export_claim.private.json"
MANIFEST = "held_archives.private.json"


@dataclass(frozen=True)
class Recording:
    outing_id: str
    identity: dict
    predecessor_sha256: dict
    inventory: dict
    decode: dict
    readiness: dict

    @property
    def path(self) -> Path:
        return Path(self.identity["canonical_path_private"])


def _recording(context: locked.LockedContext, outing_id: str, raw: str) -> Recording:
    files = locked.readiness_files(context, raw)
    objects = {name: registry.decode(context.original_objects[pin]) for name, pin in files.items()}
    registered, = objects["registration/registration.json"]["recordings"]
    inventory, = objects["inventory.json"]["recordings"]
    decode, = objects["decode.json"]["recordings"]
    ready, = objects["readiness.json"]["recordings"]
    for row in (inventory, decode, ready):
        require(row["raw_sha256"] == raw == registered["raw_sha256"]
                and row["size_bytes"] == registered["size_bytes"]
                and row["recording_id"] == registered["recording_id"], "blind_export_recording_lineage")
    require(ready["status"] == "complete" and ready["recorded_input_causality_checked"] is True,
            "blind_export_preserved_condition_support")
    return Recording(outing_id, registered, files, inventory["inventory"], decode["decode_check"], ready)


def _prepare(project, selection, experiment_directory, experiment_pin, output, registry_directories, source_identity):
    watched = {}
    choices = handoff.pinned(selection / evaluation.CHOICES, CHOICES_SHA256, watched)
    identity = choices["identity"]
    require(choices["status"] == evaluation.FROZEN and choices["held_outcomes_opened"] is False
            and choices["native_choice_parity"]["passed"] is True and choices["protocol"] == policy.PROTOCOL
            and identity["held_cohort_sha256"] == COHORT_SHA256
            and identity["source"]["consumer_git_tree"] == CHOICES_TREE
            and identity["source"]["consumer_runtime_versions"] == source_identity["consumer_runtime_versions"],
            "blind_export_reviewed_selection_required")
    plan = handoff.pinned(selection / evaluation.PLAN, choices["plan_sha256"], watched)
    equal(plan["identity"], identity, "blind_export_selection_plan_identity")
    equal(plan["held_roster"], evaluation._roster_summary(OUTINGS), "blind_export_selection_plan_roster")
    require(not any(os.path.lexists(selection / name) for name in (evaluation.EVALUATION, evaluation.EVALUATION_CLAIM)),
            "blind_export_evaluation_already_claimed")
    equal(experiment_pin, identity["original_experiment_sha256"], "blind_export_original_experiment")
    marker = handoff.pinned(experiment_directory / "experiment.json", experiment_pin, watched)
    request = handoff.pinned(experiment_directory / "request.json", marker["request_sha256"], watched)
    experiment.validate_request(request)
    equal(request["expected_cohort_sha256"], COHORT_SHA256, "blind_export_original_cohort")
    lock = experiment.resolve(project, request["cohort_directory"])
    original_registry = experiment.resolve(project, request["original_registry_directory"])
    checkpoints = [locked.RegistryCheckpoint(experiment.resolve(project, row["directory"]), row["sha256"])
                   for row in request["descendants"]]
    experiment_registry = checkpoints[-1] if checkpoints else locked.RegistryCheckpoint(
        original_registry, request["expected_original_registry_sha256"])
    equal(experiment_registry.sha256, marker["latest_registry_sha256"], "blind_export_experiment_registry")
    latest = []
    for directory in registry_directories:
        directory = experiment.metadata_path(directory)
        path = directory / "registry.json"
        _, pin, _ = read_json(path)
        handoff.pinned(path, pin, watched)
        latest.append(locked.RegistryCheckpoint(directory, pin))
    all_checkpoints = checkpoints + latest
    registry.separate_output(output, [selection, experiment_directory, lock, original_registry,
                                     *(checkpoint.directory for checkpoint in all_checkpoints)])
    handoff.pinned(lock / "cohort.json", COHORT_SHA256, watched)
    handoff.pinned(original_registry / "registry.json", request["expected_original_registry_sha256"], watched)
    for checkpoint in all_checkpoints:
        handoff.pinned(checkpoint.directory / "registry.json", checkpoint.sha256, watched)
    context = locked.load_context(cohort_directory=lock, expected_cohort_sha256=COHORT_SHA256,
                                  original_registry_directory=original_registry, descendants=all_checkpoints)
    locked.require_project_history(context, project)
    roster = {row["outing_id"]: row for row in context.cohort["outings"] if row["cohort_role"] == "final_test"}
    require(set(roster) == set(OUTINGS) and all(len(row["raw_sha256"]) == 1 for row in roster.values()),
            "blind_export_exact_locked_roster")
    recordings = [_recording(context, oid, roster[oid]["raw_sha256"][0]) for oid in OUTINGS]
    raw_states = {}
    for recording in recordings:
        path = recording.path
        require(path.is_absolute() and path.resolve(strict=True) == path, "blind_export_registered_path")
        registry.separate_output(output, [path])
        raw_states[path] = file_state(path)
        require(raw_states[path][2] == recording.identity["size_bytes"], "blind_export_registered_size")
    planned = {
        "revision": REVISION, "choice_sha256": CHOICES_SHA256, "cohort_sha256": COHORT_SHA256,
        "experiment_sha256": experiment_pin, "source": source_identity,
        "experiment_registry_sha256": experiment_registry.sha256, "checked_registry_sha256": context.registry_sha256,
        "registry_descendants": [{"path": str(checkpoint.directory / "registry.json"), "sha256": checkpoint.sha256}
                                 for checkpoint in latest],
        "recordings": [{**rec.identity, "outing_id": rec.outing_id, "predecessor_sha256": rec.predecessor_sha256}
                       for rec in recordings],
    }
    return planned, recordings, watched, raw_states


def _capture(recording: Recording, scratch: Path, expected_state: tuple) -> list[dict]:
    """Run the accepted numeric observer at the original clocks and resets."""
    identity = recording.identity
    observations = Observations()
    observations.phase("raw_hash")
    _resources(scratch, initial=True)
    with recording.path.open("rb") as stream:
        before = file_state(stream=stream)
        require(before == expected_state and sha256_stream(stream) == identity["raw_sha256"],
                "blind_export_raw_hash_or_identity_mismatch")
        require(file_state(stream=stream) == before and bounded._same_file(recording.path, before),
                "blind_export_raw_changed_during_hash")
        observations.phase("fresh_summary")
        fresh = read_inventory(stream, before[2])
        equal(fresh, recording.inventory, "blind_export_preserved_inventory_mismatch")
        deadline = time.monotonic() + bounded.PROCESSING_SECONDS
        observations.phase("descriptor_binding")
        with Workspace(scratch, lambda: _resources(scratch), observations, deadline) as workspace:
            sink = ScientificSink(workspace)
            observer = NumericObserver(sink)
            integrity = decoder.check_decoding(stream, before[2], fresh, sorted(bounded.TOPIC_LIMITS), scratch,
                                               workspace.checkpoint, scientific_sink=observer,
                                               processing_deadline=deadline, index_connection=workspace.index)
            equal(integrity, recording.decode, "blind_export_preserved_decode_mismatch")
            observations.phase("scientific_finalize")
            ready, availability, causal = sink.finalize()
            require(sink.failure_code is None, sink.failure_code or "blind_export_scientific_failure")
            results = {"readiness": ready, "condition_availability": availability,
                       "recorded_input_causality_checked": causal, "binding_observations": sink.binding_observations}
            equal(results, {key: recording.readiness[key] for key in results}, "blind_export_preserved_readiness_mismatch")
            candidates = collect_candidates(sink, observer, ready, causal, identity["recording_id"], 0)
            require(len(candidates) <= numeric.MAX_EDP, "blind_export_candidate_limit")
        require(file_state(stream=stream) == before and bounded._same_file(recording.path, before),
                "blind_export_raw_changed_during_capture")
    return candidates


def _archive(recording: Recording, candidates: list[dict], output: Path, producer: dict) -> dict:
    oid = recording.outing_id
    folder = output / oid
    folder.mkdir(mode=0o700)
    deadline = time.monotonic() + numeric.PUBLICATION_SECONDS

    def checkpoint():
        _checkpoint(deadline, output)

    arrays, support = numeric.build_numeric_archive(candidates)
    require(sum(a.nbytes + 16_384 for a in arrays.values()) <= numeric.MAX_NPZ_BYTES, "blind_export_npz_size_limit")
    archive = folder / numeric.ARCHIVE
    with archive.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    encoded, _ = read_bytes(archive, numeric.MAX_NPZ_BYTES, checkpoint)
    archive_pin = hashlib.sha256(encoded).hexdigest()
    audited = [{**row, "residual_available": row["residuals_m"] is not None, "conditions_available": row["conditions"] is not None}
               for row in candidates]
    decoded = _npz(encoded, audited, checkpoint)
    require(all(np.array_equal(decoded[name], array) for name, array in arrays.items()), "blind_export_npz_roundtrip")
    indices = decoded["conditioned_profile_indices"]
    rows = {"outing_id": oid, "archive_sha256": archive_pin, "conditioned_profile_indices": indices.tolist(),
            "conditioned_sequence_offsets": decoded["conditioned_sequence_offsets"].tolist(),
            **{name: decoded[name][indices].tolist() for name in reader.IDENTITIES}}
    rows_path = folder / "conditioned_rows.private.json"
    receipt = folder / "producer_receipt.private.json"
    groups = {recording.identity["recording_id"]: recording.identity["raw_sha256"]}
    entry = {"outing_id": oid, "numeric_path": f"{oid}/{archive.name}", "numeric_sha256": archive_pin,
             "row_manifest_path": f"{oid}/{rows_path.name}", "raw_sha256_by_recording": groups,
             "geometry_profile_count": support["geometric_profile_count"]}
    handoff._validate_rows(rows, groups, entry)
    spec = reader.Outing(oid, "", archive, archive_pin, entry["geometry_profile_count"], rows)
    supported = policy.scenarios(spec, decoded["conditions"])
    require(bool(supported), "blind_export_no_eligible_evaluation_sequences")
    write(rows_path, rows)
    entry["row_manifest_sha256"] = experiment.sha(rows_path)
    write(receipt, {**producer, "outing_id": oid, "raw_sha256_by_recording": groups,
                    "predecessor_sha256": recording.predecessor_sha256, "raw_hash_verified": True,
                    "archive": dict(entry), "eligible_sequences": len(supported),
                    "conditioned_profile_count": support["conditioned_profile_count"],
                    "residual_failure_counts": numeric.failures(candidates, "residual_failure_code"),
                    "condition_failure_counts": numeric.failures(candidates, "condition_failure_codes"),
                    "preserved_readiness_matched": True})
    entry["producer_receipt_sha256"] = experiment.sha(receipt)
    return entry


def run(*, action: str, project: Path, source: Path, selection: Path, experiment_directory: Path,
        output: Path, experiment_pin: str, expected_tree: str, expected_runtime: str,
        registry_directories: list[Path], approved_plan_sha256: str | None = None) -> str:
    project, source, selection, experiment_directory, output = (
        experiment.metadata_path(path) for path in (project, source, selection, experiment_directory, output))
    registry.separate_output(output, [project, source, selection, experiment_directory])
    require(action in ("plan", "export"), "blind_export_action")
    guarded = lambda: source_guard(source, expected_tree, expected_runtime)
    with project_lock(project):
        identity = guarded()
        planned, recordings, watched, raw_states = _prepare(
            project, selection, experiment_directory, experiment_pin, output, registry_directories, identity)
        if action == "plan":
            output.mkdir(mode=0o700)
            write(output / PLAN, planned)
            return experiment.sha(output / PLAN)

        approved = handoff.pinned(output / PLAN, approved_plan_sha256, watched)
        equal(approved, planned, "blind_export_plan_changed")
        require(not any(os.path.lexists(output / name) for name in (CLAIM, MANIFEST)), "blind_export_attempt_already_claimed")
        _resources(output, initial=True)
        decoder.check_dependencies()
        import lz4.frame  # noqa: F401
        import zstandard  # noqa: F401
        check_configuration(output)
        producer = {"revision": REVISION, "source": identity, "approved_plan_sha256": approved_plan_sha256,
                    "choice_sha256": CHOICES_SHA256, "cohort_sha256": COHORT_SHA256,
                    "checked_registry_sha256": planned["checked_registry_sha256"]}
        write(output / CLAIM, producer)
        phase = "recording_capture"
        try:
            entries = []
            for recording in recordings:
                print("Preparing", recording.outing_id, flush=True)
                candidates = _capture(recording, output, raw_states[recording.path])
                entries.append(_archive(recording, candidates, output, producer))
                del candidates
            phase = "manifest_publication"
            equal(guarded(), identity, "blind_export_source_changed")
            require(all(file_state(path) == old for path, old in {**watched, **raw_states}.items()),
                    "blind_export_inputs_changed")
            for entry in entries:
                for path_field, pin_field in (("numeric_path", "numeric_sha256"), ("row_manifest_path", "row_manifest_sha256")):
                    equal(experiment.sha(output / entry[path_field]), entry[pin_field], "blind_export_artifact_changed")
                receipt = output / entry["outing_id"] / "producer_receipt.private.json"
                equal(experiment.sha(receipt), entry["producer_receipt_sha256"], "blind_export_producer_receipt_changed")
            manifest = {"revision": handoff.HELD_REVISION, "cohort_sha256": COHORT_SHA256,
                        "target": experiment.PROTOCOL["target"], "attestations": dict.fromkeys(handoff.ATTESTATIONS, True),
                        "registry_descendants": planned["registry_descendants"], "outings": entries}
            write(output / MANIFEST, manifest)
            return experiment.sha(output / MANIFEST)
        except Exception as error:
            write(output / "blind_export_failure.private.json",
                  {"phase": phase, "error_type": type(error).__name__, "message": str(error)})
            raise
