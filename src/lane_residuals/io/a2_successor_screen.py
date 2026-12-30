"""Reconcile the archived counts screen and its registered clock evidence."""

from collections import Counter
import csv
from dataclasses import asdict, dataclass
from datetime import datetime
import io
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from ..domain.artifact_registry import digest, require
from ..domain.independent_outing_intake import OutingEligibilityEvidence, evaluate_outing_eligibility
from . import artifact_registry as registry, development_experiment as experiment
from .generic_cohort import _validate_readiness
from .numeric_export_inputs import equal, read_bytes
from .spatial_planner_pilot import _verified_zip

SUMMARY = "screening_result.private.json"
CORPUS = "corpus.private.json"
ATTEMPT = "attempt.private.json"
LINEAGE = {
    "registration/registration.json": "registration/registration.json",
    "registration/source_specification.json": "registration/source_specification.json",
    "inventory.json": "inventory/recording_inventory.json",
    "decode.json": "decode/recording_decode_check.json",
    "readiness.json": "readiness/bounded_recording_readiness.json",
}
ARTIFACTS = set(LINEAGE.values()) | {"source_specification.json", "run.log"}
STATES = {"historical_readiness_verified", "needs_screening", "manage_as_available"}
NEAR_GAP_NS = 600 * 10**9
EXPANDED_LEGACY_RECORDING_COUNT = 67  # Accepted v0.12.1 expanded corpus.


@dataclass(frozen=True)
class Screen:
    corpus: dict
    receipt_sha256: str
    corpus_sha256: str
    generated_at: datetime
    rows: dict
    registrations: list


def interval(start: int | str | None, stop: int | str | None) -> list[int] | None:
    """Compare clock bounds only when both sides publish a usable interval."""
    if start in (None, "") or stop in (None, ""):
        return None
    require(all(type(value) is int or (type(value) is str and value.isdecimal()) for value in (start, stop)),
            "successor_clock_interval_integer")
    begin, end = int(start), int(stop)
    require(0 <= begin <= end <= 2**64 - 1, "successor_invalid_clock_interval")
    return [begin, end] if end > begin and end > 0 else None


def _clocks(inventory: dict, readiness: dict, raw: str, registration_pin: str) -> dict:
    clocks = []
    for report in (inventory, readiness):
        require(report["registration_sha256"] == registration_pin, "successor_clock_report_registration_mismatch")
        rows = [row for row in report["recordings"] if row["raw_sha256"] == raw]
        require(len(rows) == 1 and rows[0]["status"] == "complete", "successor_clock_report_recording_mismatch")
        clocks.append(rows[0])
    inventory_row, readiness_row = clocks
    statistics = inventory_row["inventory"]["advertised_statistics"] or {}
    source = readiness_row["readiness"]["source_clock_order"]["estimate"]
    return {
        "source_interval_ns": interval(source["minimum_timestamp_ns_decimal"], source["maximum_timestamp_ns_decimal"]),
        "log_interval_ns": interval(statistics.get("log_start_ns_decimal"), statistics.get("log_end_ns_decimal")),
    }


def _native_screen(archive: ZipFile, row: dict, path: str, attempt: dict, sums: dict) -> tuple[dict, tuple]:
    """Recover the same count gate and both clocks from the pinned native predecessors."""
    prefix = Path(path).parent
    files = {name: (prefix / relative).as_posix() for name, relative in LINEAGE.items()}
    lineage = {name: sums[member] for name, member in files.items()}
    raw = digest(attempt["raw_sha256"])
    with TemporaryDirectory(prefix="mpr-successor-readiness-") as temp:
        root = Path(temp)
        for name, member in files.items():
            target = root / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(archive.read(member))
        support = _validate_readiness(root, raw)
        registration, _, _ = registry.read_json(root / "registration/registration.json")
        specification, _, _ = registry.read_json(root / "registration/source_specification.json")
        inventory, _, _ = registry.read_json(root / "inventory.json")
        readiness, _, _ = registry.read_json(root / "readiness.json")
    identity, = registration["recordings"]
    require(identity["canonical_path_private"] == attempt["path_private"] and identity["size_bytes"] == row["size_bytes"]
            and tuple(Path(identity["canonical_path_private"]).parts[-2:]) == tuple(Path(row["relative_mcap"]).parts),
            "successor_screen_raw_identity")
    clocks = _clocks(inventory, readiness, raw, lineage["registration/registration.json"])
    require(clocks["log_interval_ns"] == interval(*row["advertised_log_interval_ns"]),
            "successor_screen_log_interval_mismatch")
    usable = support["raw_usable"]
    duration = support["source_stop_ns"] - support["source_start_ns"] if usable else 0
    frames = support["complete_frame_count"] if usable else 0
    evidence = OutingEligibilityEvidence(int(usable), duration, duration >= 0, support["topology_candidate_count"],
        support["non_sensor_topology_candidate_count"], frames, support["complete_sequence_count"] if usable else 0, frames)
    eligibility = asdict(evaluate_outing_eligibility(evidence))
    equal(eligibility, attempt["one_recording_count_gates"], "successor_screen_count_decision_replay")
    entry = {"raw_sha256": raw, "counts": asdict(evidence), "capture_identity": identity, "screen_members": files,
             "predecessor_sha256": lineage, **clocks, "eligibility": eligibility}
    return entry, (specification, registration, lineage["registration/registration.json"])


def _members(names: list[str]) -> dict[str, set[str]]:
    """Check exact metadata member types before the ZIP reader reads member bytes."""
    attempts = {}
    for name in set(names) - {"SHA256SUMS", SUMMARY, CORPUS}:
        parts = name.split("/")
        require(len(parts) >= 4 and parts[0] == "attempts" and parts[1] not in ("", ".", "..")
                and re.fullmatch(r"attempt_[0-9]{4}", parts[2])
                and "/".join(parts[3:]) in ARTIFACTS | {ATTEMPT}, "successor_screen_counts_only_members")
        attempts.setdefault("/".join(parts[:3]), set()).add("/".join(parts[3:]))
    return attempts


def read_screen(path: Path, pin: str, store: registry.ObjectStore) -> Screen:
    """Match the corpus, report and attempt inventory before accepting any passing row."""
    path = experiment.metadata_path(path)
    raw, state = read_bytes(path, 64 * 1024**2)
    require(store.watch(path, raw, state) == digest(pin), "successor_screen_bundle_digest")
    with ZipFile(io.BytesIO(raw)) as archive:
        members = _members(archive.namelist())
    with _verified_zip(raw) as (archive, sums):
        summary = registry.decode(archive.read(SUMMARY))
        corpus = registry.decode(archive.read(CORPUS))
        require(summary["format"] == "mpr_existing_recording_screen_result_v1" and summary["plan_only"] is False
                and summary["stop_reason"] is None and summary["physical_outings_admitted"] is False
                and summary["corpus_sha256"] == sums[CORPUS]
                and corpus["format"] == "mpr_existing_recording_screen_v1"
                and corpus["historical_support_verified_without_raw_rehashing"] is True
                and summary["source"] == corpus["source"], "successor_completed_count_screen_required")
        generated_at = datetime.fromisoformat(summary["generated_utc"])
        require(generated_at.utcoffset() is not None, "successor_screen_date_requires_timezone")
        inventories, rows = ({r["folder"]: r for r in table} for table in (corpus["recordings"], summary["recordings"]))
        equal(len(inventories), len(corpus["recordings"]), "successor_corpus_unique_inventory")
        equal(len(rows), len(summary["recordings"]), "successor_screen_unique_inventory")
        require(inventories.keys() == rows.keys(), "successor_screen_corpus_roster_mismatch")
        equal(dict(Counter(row["screen_status"] for row in rows.values())), summary["statuses"], "successor_screen_status_totals")
        attempts = {}
        for prefix, files in sorted(members.items()):
            _, folder, _ = prefix.split("/")
            require(folder in inventories and inventories[folder]["state"] != "historical_readiness_verified"
                    and ATTEMPT in files, "successor_unmatched_screen_attempt")
            path = prefix + "/" + ATTEMPT
            attempt = registry.decode(archive.read(path))
            require(attempt["folder"] == folder, "successor_screen_attempt_folder")
            equal(attempt["artifact_sha256"], {name: sums[prefix + "/" + name] for name in files - {ATTEMPT}},
                  "successor_screen_predecessor_pins")
            attempts.setdefault(folder, []).append((path, attempt))
        seen, registrations, records = set(), [], {}
        for folder, item in inventories.items():
            row = rows[folder]
            equal({key: row[key] for key in item}, item, "successor_screen_corpus_row_mismatch")
            state, status = item["state"], row["screen_status"]
            require(state in STATES, "successor_unknown_corpus_state")
            preserved = attempts.get(folder, [])
            entry = {"folder": folder, "role": item.get("role"), "raw_sha256": item.get("raw_sha256")}
            if state == "historical_readiness_verified":
                require(status == state and not preserved and "attempt" not in row, "successor_historical_screen_status")
                digest(entry["raw_sha256"])
                entry.update(exclusion="historical_recording")
            else:
                equal(row["attempt_statuses"], [a["status"] for _, a in preserved], "successor_screen_attempt_history")
                complete = [(p, a) for p, a in preserved if a["status"] == "screen_complete"]
                if status == "recording_not_local":
                    require(state == "manage_as_available" and row["local_availability"] == status
                            and not complete and not preserved and "attempt" not in row
                            and entry["raw_sha256"] is None and item["relative_mcap"] is None,
                            "successor_unavailable_screen_status")
                    entry.update(exclusion="recording_not_local")
                else:
                    require(status == "screen_complete" and state == "needs_screening" and len(complete) == 1
                            and complete[0] == preserved[-1], "successor_unresolved_screen_recording")
                    path, attempt = complete[0]
                    equal(path, row["latest_preserved_attempt"], "successor_screen_latest_attempt")
                    equal(attempt, row["attempt"], "successor_screen_attempt_receipt")
                    require(set(attempt["artifact_sha256"]) == ARTIFACTS, "successor_complete_attempt_member_set")
                    data, registration = _native_screen(archive, row, path, attempt, sums)
                    require(entry["raw_sha256"] in (None, data["raw_sha256"]), "successor_screen_corpus_raw_mismatch")
                    entry.update(data, exclusion=None if data["eligibility"]["technically_eligible"] else "failed_count_gates")
                    registrations.append(registration)
            raw_pin = entry["raw_sha256"]
            require(raw_pin not in seen, "successor_screen_duplicate_raw")
            if raw_pin is not None:
                seen.add(raw_pin)
            records[folder] = entry
    require(any(row["exclusion"] is None for row in records.values()), "successor_no_count_eligible_recordings")
    return Screen(corpus, sums[SUMMARY], sums[CORPUS], generated_at, records, registrations)


def historical_clocks(screen: Screen, history: dict, objects: Path, original_cohort: str,
                      original_registry: str, store: registry.ObjectStore) -> dict:
    """Use only the original registry's JSON objects to replay historical clock bounds."""
    equal((screen.corpus["historical_cohort_sha256"], screen.corpus["historical_registry_sha256"]),
          (original_cohort, original_registry), "successor_screen_original_history_binding")
    records = {row["raw_sha256"]: row for row in history["records"]}
    rows = {row["raw_sha256"]: row for row in screen.corpus["recordings"] if row["state"] == "historical_readiness_verified"}
    require(rows.keys() == records.keys(), "successor_screen_historical_scope")
    equal(dict(Counter(row["role"] for row in rows.values())), screen.corpus["historical_role_counts"], "successor_screen_historical_roles")
    lineage = {}
    for event in history["events"]:
        if event["kind"] == "registration":
            reports = {r["role"]: r["sha256"] for r in event["reports"]}
            if not {"inventory", "readiness"} <= set(reports):
                continue
            pins = (event["files"]["registration.json"], reports["inventory"])
            readiness = reports["readiness"]
        elif event["kind"] == "archive":
            files = event["files"]
            pins = (files["registration/registration.json"], files["lineage/inventory.json"])
            readiness = files["lineage/readiness.json"]
        else:
            continue
        if readiness in lineage:
            equal(lineage[readiness], pins, "successor_ambiguous_historical_clock_lineage")
        lineage[readiness] = pins
    indexed = {}
    object_pins = set(history["objects_sha256"])
    for raw, row in rows.items():
        record = records[raw]
        require([row["folder"], Path(row["relative_mcap"]).name] == list(Path(row["relative_mcap"]).parts)
                and any(Path(path).parts[-2:] == tuple(Path(row["relative_mcap"]).parts) for path in record["canonical_paths_private"])
                and row["size_bytes"] == record["size_bytes"], "successor_historical_screen_recording_identity")
        readiness_pin = digest(row["readiness_sha256"])
        data = {"source_interval_ns": None, "log_interval_ns": None}
        clock_pins = {}
        if readiness_pin in lineage:
            registration_pin, inventory_pin = lineage[readiness_pin]
            clock_pins = {"registration": registration_pin, "inventory": inventory_pin, "readiness": readiness_pin}
            require(set(clock_pins.values()) <= object_pins, "successor_clock_object_missing")
            reports = {}
            for name in ("inventory", "readiness"):
                pin = digest(clock_pins[name])
                source = experiment.metadata_path(objects / pin)
                reports[name] = registry.decode(store.objects[store.add(source, pin)])
            data = _clocks(reports["inventory"], reports["readiness"], raw, registration_pin)
            equal(data["log_interval_ns"], interval(*row["advertised_log_interval_ns"]),
                  "successor_historical_log_interval_mismatch")
        indexed[raw] = {"raw_sha256": raw, "folder": row["folder"], "role": row["role"],
                        "clock_evidence_sha256": clock_pins, **data}
    return indexed


def legacy_clocks(configuration: Path, inventory: Path, pins: dict, store: registry.ObjectStore) -> dict:
    """Exclude the complete accepted v0.12.1 legacy corpus using its archived metadata."""
    configuration = experiment.metadata_path(configuration)
    inventory = experiment.metadata_path(inventory)
    mapping = registry.decode(store.objects[store.add(configuration, pins["session_map"])])
    require(type(mapping) is dict and all(Path(name).name == name and Path(name).suffix.lower() == ".mcap"
            and type(session) is str and session.strip() for name, session in mapping.items()), "successor_legacy_session_map")
    require(len(mapping) == EXPANDED_LEGACY_RECORDING_COUNT,
            f"successor_legacy_session_map_count expected={EXPANDED_LEGACY_RECORDING_COUNT} found={len(mapping)}")
    rows = list(csv.DictReader(io.StringIO(store.objects[store.add(inventory, pins["inventory"])].decode("utf-8"))))
    require(len(rows) == EXPANDED_LEGACY_RECORDING_COUNT,
            f"successor_legacy_inventory_count expected={EXPANDED_LEGACY_RECORDING_COUNT} found={len(rows)}")
    equal(sorted(row["mcap_basename_private"] for row in rows), sorted(mapping), "successor_legacy_inventory_scope")
    result = {}
    for row in rows:
        raw = digest(row["sha256"])
        require(raw not in result and row["drive_map_covered"] == "True", "successor_legacy_inventory_identity")
        result[raw] = {"raw_sha256": raw, "folder": row["mcap_basename_private"], "role": "legacy_development",
                       "source_interval_ns": interval(row["first_estimate_source_time_ns_private"], row["last_estimate_source_time_ns_private"]),
                       "log_interval_ns": interval(row["internal_start_log_time_ns_private"], row["internal_end_log_time_ns_private"])}
    return result
