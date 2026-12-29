"""Replay count evidence and reserve a new final roster alongside the original lock."""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
import io
import os
from pathlib import Path
import stat
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from ..domain import a2_matched_budget as budget, generic_cohort as cohort, numeric_export as numeric
from ..domain.artifact_registry import MAX_EVENTS, digest, keys, require
from ..domain.independent_outing_intake import OutingEligibilityEvidence, evaluate_outing_eligibility
from . import a2_matched_budget as held, artifact_registry as registry, development_experiment as experiment
from .generic_cohort import _validate_readiness
from .numeric_export_inputs import equal, read_bytes
from .spatial_planner_pilot import _verified_zip
from ..workflows.development_experiment import project_lock, source_guard

REVISION = "a2-successor-evaluation-holdout-v1"
PLAN = "capture_plan.private.json"
LOCK = "successor_holdout.private.json"
DECLARATION = "owner_request.private.json"
LOCATION = Path("data/catalog/private/a2_successor_holdouts")
EVIDENCE = {"experiment", "budget_plan", "consumed_claim", "consumed_manifest", "screen"}
LINEAGE = {
    "registration/registration.json": "registration/registration.json",
    "registration/source_specification.json": "registration/source_specification.json",
    "inventory.json": "inventory/recording_inventory.json",
    "decode.json": "decode/recording_decode_check.json",
    "readiness.json": "readiness/bounded_recording_readiness.json",
}


@dataclass(frozen=True)
class EvidencePaths:
    experiment: Path
    budget_plan: Path
    consumed_claim: Path
    consumed_manifest: Path
    screen: Path


def _read(store: registry.ObjectStore, path: Path, pin: str | None = None) -> tuple[dict, str]:
    path = experiment.metadata_path(path)
    value_pin = store.add(path, pin)
    value = registry.decode(store.objects[value_pin])
    require(type(value) is dict, "successor_expected_json_object")
    return value, value_pin


def _request(value: dict) -> None:
    keys(value, {"revision", "study", "evidence_sha256", "owner_statement", "session_declaration"})
    require(value["revision"] == REVISION and value["study"] == "matched_whole_outing_budgets",
            "successor_request_revision_or_study")
    keys(value["evidence_sha256"], EVIDENCE)
    for pin in value["evidence_sha256"].values():
        digest(pin)
    owner = value["owner_statement"]
    keys(owner, {"recorded_on", "basis_private", "distinct_from_one_another", "distinct_from_previously_used_drives"})
    date.fromisoformat(cohort.text(owner["recorded_on"]))
    cohort.text(owner["basis_private"])
    require(owner["distinct_from_one_another"] is True and owner["distinct_from_previously_used_drives"] is True,
            "successor_owner_separation_confirmation_required")


def _historical_context(project: Path, path: Path, pin: str, store: registry.ObjectStore) -> tuple[dict, dict, dict, list[str]]:
    marker, _ = _read(store, path, pin)
    request, _ = _read(store, path.with_name("request.json"), marker["request_sha256"])
    experiment.validate_request(request)
    require(marker["original_cohort_sha256"] == request["expected_cohort_sha256"]
            and marker["original_registry_sha256"] == request["expected_original_registry_sha256"],
            "successor_experiment_original_cohort_binding")
    directory = experiment.resolve(project, request["cohort_directory"])
    original, _ = _read(store, directory / "cohort.json", marker["original_cohort_sha256"])
    declaration, _ = _read(store, directory / "session_declaration.json", original["session_declaration_sha256"])
    _read(store, directory / "cohort_manifest.json", original["manifest_sha256"])
    require(original["contract_revision"] == cohort.REVISION and original["status"] == "complete"
            and original["cohort_lock_created"] is True and original["roles_assigned"] is True
            and original["registry_sha256"] == marker["original_registry_sha256"], "successor_locked_original_required")

    registry_path = experiment.resolve(project, request["original_registry_directory"]) / "registry.json"
    current, tip = _read(store, registry_path, original["registry_sha256"])
    ancestry = [tip]
    for step in request["descendants"]:
        snapshot, child = _read(store, experiment.resolve(project, step["directory"]) / "registry.json", step["sha256"])
        require(child not in ancestry and snapshot["contract_revision"] == registry.policy.REVISION
                and snapshot["parent_registry_sha256"] == tip, "successor_original_registry_parent_chain")
        equal(snapshot["events"][:len(current["events"])], current["events"], "successor_original_registry_event_prefix")
        require(set(current["objects_sha256"]) <= set(snapshot["objects_sha256"]), "successor_original_registry_objects")
        current, tip = snapshot, child
        ancestry.append(tip)
    require(tip == marker["latest_registry_sha256"], "successor_experiment_registry_tip")
    historical = {row["raw_sha256"] for row in current["records"]}
    membership = cohort.parse_declaration(declaration, historical)
    require(all(membership.get(raw) == row["session_id_private"]
                for row in original["outings"] for raw in row["raw_sha256"]), "successor_original_session_membership")
    return original, membership, current, ancestry


def _consumed(paths: EvidencePaths, pins: dict, original: dict, ancestry: list[str], store: registry.ObjectStore) -> dict:
    claim, _ = _read(store, paths.consumed_claim, pins["consumed_claim"])
    manifest, _ = _read(store, paths.consumed_manifest, pins["consumed_manifest"])
    keys(manifest, held.HELD_FIELDS)
    keys(manifest["attestations"], held.ATTESTATIONS)
    require(claim["protocol"]["revision"] == "a2-held-intact-window-policy-comparison-v1"
            and claim["held_manifest_sha256"] == pins["consumed_manifest"]
            and claim["held_cohort_sha256"] == manifest["cohort_sha256"]
            and claim["exposure_registry"]["checked_registry_sha256"] in ancestry
            and manifest["revision"] == held.HELD_REVISION
            and manifest["target"] == experiment.PROTOCOL["target"]
            and all(value is True for value in manifest["attestations"].values()), "successor_consumed_holdout_evidence")
    expected = {o["outing_id"]: sorted(o["raw_sha256"]) for o in original["outings"] if o["cohort_role"] == "final_test"}
    entries = manifest["outings"]
    require(bool(expected) and len(entries) == len(expected), "successor_consumed_holdout_count")
    equal({o["outing_id"]: sorted(o["raw_sha256_by_recording"].values()) for o in entries}, expected,
          "successor_consumed_holdout_raw_mapping")
    return {"claim_sha256": pins["consumed_claim"], "manifest_sha256": pins["consumed_manifest"], "outings": expected}


def _calibration(paths: EvidencePaths, pins: dict, original: dict, original_cohort_pin: str, store: registry.ObjectStore) -> dict:
    plan, _ = _read(store, paths.budget_plan, pins["budget_plan"])
    equal(plan["protocol"], budget.PROTOCOL, "successor_historical_budget_protocol")
    require(plan["held_outcomes_opened"] is False
            and plan["identity"]["original_experiment_sha256"] == pins["experiment"]
            and plan["identity"]["held_cohort_sha256"] == original_cohort_pin, "successor_historical_budget_identity")
    development = {row["outing_id"] for row in original["outings"] if row["cohort_role"] == "development"}
    donors = plan["labelled_calibration_outings"]
    queries = plan["development_query_outings"]
    subsets = budget.memberships(donors)
    require(set(donors) <= set(queries) <= development
            and plan["excluded_prior_outer_outing"] in development - set(queries)
            and bool(plan["catalogue"]) and bool(plan["contexts"]), "successor_calibration_roles")
    return {"historical_plan_sha256": pins["budget_plan"], "donor_outings": sorted(donors),
            "query_outings": queries, "consulted_audit_outing": plan["excluded_prior_outer_outing"],
            "subsets": [list(subset) for subset in subsets], "context_count": len(plan["contexts"]),
            "catalogue_count": len(plan["catalogue"]), "reference": "five_outing_intact_empirical_windows"}


def _native_screen(archive: ZipFile, row: dict, sums: dict) -> tuple[dict, tuple, bool]:
    path = Path(row["latest_preserved_attempt"])
    require(len(path.parts) == 4 and path.parts[:2] == ("attempts", row["folder"])
            and path.name == "attempt.private.json", "successor_screen_attempt_path")
    attempt = registry.decode(archive.read(path.as_posix()))
    equal(attempt, row["attempt"], "successor_screen_attempt_receipt")
    require(attempt["folder"] == row["folder"] and attempt["status"] == "screen_complete", "successor_screen_stage")
    files = {name: (path.parent / relative).as_posix() for name, relative in LINEAGE.items()}
    lineage = {name: sums[member] for name, member in files.items()}
    equal(lineage, {name: attempt["artifact_sha256"][relative] for name, relative in LINEAGE.items()},
          "successor_screen_predecessor_pins")
    raw = digest(attempt["raw_sha256"])
    with TemporaryDirectory(prefix="mpr-successor-readiness-") as temp:
        root = Path(temp)
        (root / "registration").mkdir()
        for name, member in files.items():
            (root / name).write_bytes(archive.read(member))
        support = _validate_readiness(root, raw)
        registration, _, _ = registry.read_json(root / "registration/registration.json")
        specification, _, _ = registry.read_json(root / "registration/source_specification.json")
    identity, = registration["recordings"]
    require(identity["canonical_path_private"] == attempt["path_private"] and identity["size_bytes"] == row["size_bytes"],
            "successor_screen_raw_identity")
    usable = support["raw_usable"]
    duration = support["source_stop_ns"] - support["source_start_ns"] if usable else 0
    frames = support["complete_frame_count"] if usable else 0
    evidence = OutingEligibilityEvidence(int(usable), duration, duration >= 0, support["topology_candidate_count"],
        support["non_sensor_topology_candidate_count"], frames, support["complete_sequence_count"] if usable else 0, frames)
    eligible = evaluate_outing_eligibility(evidence)
    equal(asdict(eligible), attempt["one_recording_count_gates"], "successor_screen_count_decision_replay")
    entry = {"raw_sha256": raw, "counts": asdict(evidence), "capture_identity": identity, "screen_members": files,
             "predecessor_sha256": lineage}
    return entry, (specification, registration, lineage["registration/registration.json"]), eligible.technically_eligible


def _screen(path: Path, pin: str, store: registry.ObjectStore) -> tuple[dict, list[tuple], str]:
    path = experiment.metadata_path(path)
    raw, state = read_bytes(path, 64 * 1024**2)
    require(store.watch(path, raw, state) == digest(pin), "successor_screen_bundle_digest")
    with ZipFile(io.BytesIO(raw)) as archive:
        require(all(name == "SHA256SUMS" or Path(name).suffix in (".json", ".log") for name in archive.namelist()),
                "successor_screen_counts_only_members")
    candidates, registrations, seen = {}, [], set()
    with _verified_zip(raw) as (archive, sums):
        receipt = "screening_result.private.json"
        summary = registry.decode(archive.read(receipt))
        require(summary["format"] == "mpr_existing_recording_screen_result_v1" and summary["plan_only"] is False
                and summary["stop_reason"] is None and summary["physical_outings_admitted"] is False
                and summary["corpus_sha256"] == sums["corpus.private.json"], "successor_completed_count_screen_required")
        rows = summary["recordings"]
        require(type(rows) is list and len(rows) == len({row["folder"] for row in rows}), "successor_screen_unique_inventory")
        equal(dict(Counter(row["screen_status"] for row in rows)), summary["statuses"], "successor_screen_status_totals")
        require(set(summary["statuses"]) <= {"screen_complete", "historical_readiness_verified", "recording_not_local"},
                "successor_screen_unresolved_recording_status")
        for row in rows:
            if row["screen_status"] == "screen_complete":
                entry, registration, eligible = _native_screen(archive, row, sums)
                raw_pin = entry["raw_sha256"]
                require(raw_pin not in seen, "successor_screen_duplicate_raw")
                seen.add(raw_pin)
                registrations.append(registration)
                if eligible:
                    candidates[raw_pin] = entry
    require(bool(candidates), "successor_no_count_eligible_recordings")
    return candidates, registrations, sums[receipt]


def _holdouts(declaration: dict, candidates: dict, registrations: list, history: dict, old_membership: dict) -> list[dict]:
    membership = cohort.parse_declaration(declaration, set(candidates))
    require(set(membership) == set(candidates) and len(set(membership.values())) == len(candidates)
            and not set(membership.values()) & set(old_membership.values()), "successor_whole_screen_separate_held_sessions")
    new = registry.policy.build_index(registrations, [], [], [], {})
    old_raws = {row["raw_sha256"] for row in history["records"]}
    old_paths = {path for row in history["records"] for path in row["canonical_paths_private"]}
    require(not set(candidates) & old_raws and not any(
        row["capture_identity"]["canonical_path_private"] in old_paths for row in candidates.values()),
        "successor_history_raw_or_path_overlap")
    records = history["records"] + [row for row in new if row["raw_sha256"] not in old_raws]
    graph = cohort.identity_components({**history, "records": records}, {**old_membership, **membership})
    result = []
    for index, (raw, evidence) in enumerate(sorted(candidates.items()), 1):
        link = graph[raw]
        require(link["possible_component_raw_count"] == 1 and not (link["identity_conflict"]
                or link["session_link_unresolved"] or link["linked_development_exclusion"]), "successor_possible_session_or_exposure_link")
        result.append({**evidence, "outing_id": f"successor_outing_{index:03d}", "session_id_private": membership[raw],
                       "possible_component_sha256": link["possible_component_sha256"], "cohort_role": "final_test"})
    return result


def _project_history(project: Path, latest: dict, candidates: set, store: registry.ObjectStore) -> None:
    inherited = {registry.canonical(event) for event in latest["events"]}
    snapshots = sorted((project / "data/catalog/private").rglob("registry.json"))
    authorizations = sorted((project / "config/private").rglob("*.json"))
    require(max(len(snapshots), len(authorizations)) <= MAX_EVENTS, "successor_project_history_limit")
    for path in snapshots:
        snapshot, _ = _read(store, path)
        require(all(registry.canonical(event) in inherited for event in snapshot["events"]),
                "successor_original_experiment_omits_current_registry_history")
    for path in authorizations:
        value = registry.decode(store.objects[store.add(experiment.metadata_path(path))])
        is_authorization = type(value) is dict and (value.get("purpose") == numeric.AUTHORIZATION_PURPOSE
            or value.get("contract_revision") == numeric.AUTHORIZATION_REVISION)
        if (is_authorization or path.name.startswith("numeric_export_authorization_")) and registry.authorization(value):
            require(not candidates.intersection(value["authorized_raw_sha256"]), "successor_pending_development_authorization")
    store.unchanged()
    require(snapshots == sorted((project / "data/catalog/private").rglob("registry.json"))
            and authorizations == sorted((project / "config/private").rglob("*.json")), "successor_project_history_set_changed")


def _write(path: Path, raw: bytes) -> None:
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _locked(output: Path, documents: dict) -> None:
    require(output.is_dir() and not output.is_symlink() and stat.S_IMODE(output.stat().st_mode) == 0o700
            and {path.name for path in output.iterdir()} == set(documents),
            "successor_exact_lock_file_set")
    for name, content in documents.items():
        require(experiment.pinned_json(output / name, registry.sha(content))[1] == content, "successor_lock_does_not_replay")


def run(action: str, *, project: Path, source: Path, paths: EvidencePaths, owner_request: Path,
        request_sha256: str, expected_tree: str, expected_runtime: str) -> dict:
    """Publish or replay the sole successor lock for this original cohort."""
    require(action in ("inspect", "lock", "verify"), "successor_action")
    project = project.expanduser().resolve(strict=True)
    with project_lock(project):
        identity = source_guard(source, expected_tree, expected_runtime)
        store = registry.ObjectStore()
        request, request_pin = _read(store, owner_request, request_sha256)
        _request(request)
        pins = request["evidence_sha256"]
        original, original_membership, history, ancestry = _historical_context(project, paths.experiment, pins["experiment"], store)
        marker = registry.decode(store.objects[pins["experiment"]])
        original_cohort_pin = digest(marker["original_cohort_sha256"])
        consumed = _consumed(paths, pins, original, ancestry, store)
        claim = registry.decode(store.objects[pins["consumed_claim"]])
        require(claim["held_cohort_sha256"] == original_cohort_pin, "successor_consumed_original_cohort")
        calibration = _calibration(paths, pins, original, original_cohort_pin, store)
        candidates, registrations, screen_receipt_pin = _screen(paths.screen, pins["screen"], store)
        outings = _holdouts(request["session_declaration"], candidates, registrations, history, original_membership)
        _project_history(project, history, set(candidates), store)
        output = project / LOCATION / original_cohort_pin
        registry.separate_output(output, [owner_request, *vars(paths).values()])
        require(subprocess.run(["git", "-C", str(project), "check-ignore", "--no-index", "--quiet", str(output)],
                               capture_output=True).returncode == 0, "successor_gitignored_lock_required")
        plan = {"revision": REVISION, "owner_request_sha256": request_pin, "screen_bundle_sha256": pins["screen"],
                "screen_receipt_sha256": screen_receipt_pin, "original_cohort_sha256": original_cohort_pin,
                "original_experiment_sha256": pins["experiment"], "historical_registry_chain_sha256": ancestry,
                "consumed_holdouts": consumed, "calibration": calibration, "outings": outings,
                "session_evidence_status": cohort.EVIDENCE_STATUS, "capture_requires_sealed_policy_choices": True,
                "source": {key: value for key, value in identity.items() if key != "consumer_git_commit"}}
        plan_raw = experiment.encoded(plan)
        lock_raw = experiment.encoded({"revision": REVISION, "status": "a2_successor_holdout_locked",
            "plan_sha256": registry.sha(plan_raw), "original_cohort_sha256": original_cohort_pin,
            "observed_outings": len(outings), "owner_request_sha256": request_pin,
            "model_fit_authorized": False, "observed_read_authorized": False, "scoring_authorized": False})
        documents = {DECLARATION: store.objects[request_pin], PLAN: plan_raw, LOCK: lock_raw}
        equal(source_guard(source, expected_tree, expected_runtime), identity, "successor_source_changed")
        locked = os.path.lexists(output)
        if locked or action == "verify":
            _locked(output, documents)
        elif action == "lock":
            registry._private_output(project, output, [owner_request, *vars(paths).values()])
            output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with TemporaryDirectory(prefix=".successor-", dir=output.parent) as temp:
                staging = Path(temp) / "lock"
                staging.mkdir(mode=0o700)
                for name, raw in documents.items():
                    _write(staging / name, raw)
                registry._fsync_directory(staging)
                _project_history(project, history, set(candidates), store)
                require(not os.path.lexists(output), "successor_lock_destination_appeared")
                os.rename(staging, output)
                registry._fsync_directory(output.parent)
                locked = True
        return {"status": "a2_successor_holdout_locked" if locked else "a2_successor_holdout_metadata_ready",
                "lock_directory_private": str(output), "plan_sha256": registry.sha(plan_raw),
                "lock_sha256": registry.sha(lock_raw) if locked else None, "observed_outings": len(outings),
                "complete_condition_frames": sum(o["counts"]["eligible_frame_count"] for o in outings),
                "calibration_subsets": len(calibration["subsets"])}
