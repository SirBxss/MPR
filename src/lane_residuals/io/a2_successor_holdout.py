"""Replay count evidence and reserve a new final roster alongside the original lock."""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from itertools import combinations
import os
from pathlib import Path
import re
import stat
import subprocess
from tempfile import TemporaryDirectory

from ..domain import a2_matched_budget as budget, generic_cohort as cohort
from ..domain.artifact_registry import digest, keys, require
from . import a2_matched_budget as held, artifact_registry as registry, development_experiment as experiment
from . import a2_successor_screen as screen
from .a2_successor_exposure import exposure_snapshot
from .numeric_export_inputs import equal, read_bytes
from ..workflows.development_experiment import project_lock, source_guard

REVISION = "a2-successor-evaluation-holdout-v2"
PLAN = "capture_plan.private.json"
LOCK = "successor_holdout.private.json"
DECLARATION = "owner_request.private.json"
LOCATION = Path("data/catalog/private/a2_successor_holdouts")
EVIDENCE = {"experiment", "budget_plan", "consumed_claim", "consumed_manifest", "screen"}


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


def _request(value: dict) -> date:
    keys(value, {"revision", "study", "evidence_sha256", "owner_statement", "session_declaration",
                 "legacy_development", "other_previously_used_recordings", "session_pair_resolutions"})
    require(value["revision"] == REVISION and value["study"] == "matched_whole_outing_budgets",
            "successor_request_revision_or_study")
    keys(value["evidence_sha256"], EVIDENCE)
    for pin in value["evidence_sha256"].values():
        digest(pin)
    owner = value["owner_statement"]
    keys(owner, {"recorded_on", "basis_private", "distinct_from_one_another", "distinct_from_previously_used_drives"})
    recorded = date.fromisoformat(cohort.text(owner["recorded_on"]))
    require(recorded <= datetime.now(timezone.utc).date(), "successor_owner_confirmation_future")
    cohort.text(owner["basis_private"])
    require(owner["distinct_from_one_another"] is True and owner["distinct_from_previously_used_drives"] is True,
            "successor_owner_separation_confirmation_required")
    legacy = value["legacy_development"]
    if legacy is not None:
        keys(legacy, {"session_map", "inventory"})
        for pin in legacy.values():
            digest(pin)
    return recorded


def _historical_context(project: Path, path: Path, pin: str, store: registry.ObjectStore) -> tuple[dict, dict, dict, list[str], Path]:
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
        registry_path = experiment.resolve(project, step["directory"]) / "registry.json"
        ancestry.append(tip)
    require(tip == marker["latest_registry_sha256"], "successor_experiment_registry_tip")
    historical = {row["raw_sha256"] for row in current["records"]}
    membership = cohort.parse_declaration(declaration, historical)
    require(all(membership.get(raw) == row["session_id_private"]
                for row in original["outings"] for raw in row["raw_sha256"]), "successor_original_session_membership")
    return original, membership, current, ancestry, registry_path.parent / "objects"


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


def _older_exposures(request: dict) -> dict:
    entries = request["other_previously_used_recordings"]
    require(type(entries) is list, "successor_other_prior_recordings_list")
    records = {}
    for entry in entries:
        keys(entry, {"raw_sha256", "label_private", "evidence_reference_private", "source_interval_ns", "log_interval_ns"})
        raw = digest(entry["raw_sha256"])
        require(raw not in records, "successor_duplicate_prior_raw")
        cohort.text(entry["evidence_reference_private"])
        records[raw] = {"raw_sha256": raw, "folder": cohort.text(entry["label_private"]), "role": "other_prior_exposure",
                        **{key: None if entry[key] is None else screen.interval(*entry[key])
                           for key in ("source_interval_ns", "log_interval_ns")}}
    return records


def _session_pairs(candidates: dict, reference: dict, declarations: list) -> tuple[list[dict], list[dict]]:
    require(type(declarations) is list, "successor_pair_resolutions_list")
    resolved = {}
    for item in declarations:
        keys(item, {"raw_sha256", "reason_private"})
        pair = tuple(digest(raw) for raw in item["raw_sha256"])
        require(len(pair) == 2 and pair[0] < pair[1] and pair not in resolved, "successor_pair_resolution_identity")
        resolved[pair] = cohort.text(item["reason_private"])
    all_raws = {**reference, **candidates}
    table, pending, flagged = [], [], set()
    for pair in combinations(sorted(all_raws), 2):
        if pair[0] not in candidates and pair[1] not in candidates:
            continue
        left, right = (all_raws[raw] for raw in pair)
        gaps, identical = {}, []
        for clock in ("source", "log"):
            first, second = (row[clock + "_interval_ns"] for row in (left, right))
            gaps[clock] = (max(first[0], second[0]) - min(first[1], second[1])) if first and second else None
            if first and first == second:
                identical.append(clock)
        comparable = [value for value in gaps.values() if value is not None]
        if len(identical) == 2:
            status = "same_intervals_on_both_clocks"
        elif not comparable:
            status = "no_comparable_clock"
        elif min(comparable) <= 0:
            status = "clock_overlap_or_touch"
        elif min(comparable) <= screen.NEAR_GAP_NS:
            status = "short_clock_gap"
        else:
            status = "no_close_clock_evidence"
        resolution = resolved.get(pair)
        if status != "no_close_clock_evidence":
            flagged.add(pair)
        row = {"raw_sha256": list(pair), "recordings": [item["folder"] for item in (left, right)],
               "roles": [item["role"] for item in (left, right)], "signed_clock_gaps_ns": gaps,
               "status": status, "reason_private": resolution}
        table.append(row)
        if status == "same_intervals_on_both_clocks" or (pair in flagged and resolution is None):
            pending.append({key: value for key, value in row.items() if key != "reason_private"})
    require(resolved.keys() <= flagged, "successor_unmatched_pair_resolution")
    return table, pending


def _write(path: Path, raw: bytes) -> None:
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _private_bytes(path: Path) -> bytes:
    path = experiment.metadata_path(path)
    require(path.is_file() and stat.S_IMODE(path.stat().st_mode) == 0o600,
            "successor_lock_private_regular_file")
    return read_bytes(path, 64 * 1024**2)[0]


def _locked(output: Path, documents: dict) -> None:
    require(output.is_dir() and not output.is_symlink() and stat.S_IMODE(output.stat().st_mode) == 0o700
            and {path.name for path in output.iterdir()} == set(documents), "successor_exact_lock_file_set")
    for name, content in documents.items():
        require(_private_bytes(output / name) == content, "successor_lock_does_not_replay")


def _creator(identity: dict) -> dict:
    value = {key: item for key, item in identity.items() if key != "consumer_git_commit"}
    keys(value, {"consumer_git_tree", "consumer_runtime_source_sha256", "consumer_runtime_versions"})
    require(type(value["consumer_git_tree"]) is str and re.fullmatch(r"[a-f0-9]{40}", value["consumer_git_tree"]),
            "successor_creator_tree")
    digest(value["consumer_runtime_source_sha256"])
    versions = value["consumer_runtime_versions"]
    require(type(versions) is dict and type(versions.get("python")) is str
            and all(version is None or type(version) is str for version in versions.values()),
            "successor_creator_runtime_versions")
    return value


def _published(output: Path, seal: Path, expected_lock_sha256: str | None) -> tuple[dict, str]:
    lock_raw = _private_bytes(output / LOCK)
    lock_pin = registry.sha(lock_raw)
    require(_private_bytes(seal) == (lock_pin + "\n").encode(), "successor_lock_ledger_mismatch")
    require(expected_lock_sha256 in (None, lock_pin), "successor_expected_lock_digest_mismatch")
    lock = registry.decode(lock_raw)
    plan_raw = _private_bytes(output / PLAN)
    require(registry.sha(plan_raw) == lock["plan_sha256"], "successor_published_plan_digest_mismatch")
    return registry.decode(plan_raw), lock_pin


def published_plan(project: Path, original_cohort_sha256: str, lock_sha256: str, plan_sha256: str) -> dict:
    """Read the exact sealed successor plan without resolving any recording endpoint."""
    directory = Path(project).absolute() / LOCATION / digest(original_cohort_sha256)
    seal = directory.with_suffix(".sha256")
    require(_private_bytes(seal) == (digest(lock_sha256) + "\n").encode(), "successor_lock_ledger_mismatch")
    require(directory.is_dir() and directory.resolve() == directory and stat.S_IMODE(directory.stat().st_mode) == 0o700
            and {path.name for path in directory.iterdir()} == {LOCK, PLAN, DECLARATION}, "successor_exact_lock_file_set")
    lock_raw, plan_raw, request_raw = (_private_bytes(directory / name) for name in (LOCK, PLAN, DECLARATION))
    require(registry.sha(lock_raw) == lock_sha256 and registry.sha(plan_raw) == digest(plan_sha256),
            "successor_published_digest_mismatch")
    lock, plan = registry.decode(lock_raw), registry.decode(plan_raw)
    keys(lock, {"revision", "status", "plan_sha256", "original_cohort_sha256", "observed_outings", "owner_request_sha256",
                "model_fit_authorized", "observed_read_authorized", "scoring_authorized"})
    require(lock["status"] == "a2_successor_holdout_locked" and lock["revision"] == plan["revision"] == REVISION
            and lock["plan_sha256"] == plan_sha256 and lock["original_cohort_sha256"] == original_cohort_sha256
            and plan["original_cohort_sha256"] == original_cohort_sha256
            and lock["owner_request_sha256"] == plan["owner_request_sha256"] == registry.sha(request_raw)
            and lock["observed_outings"] == len(plan["outings"]) and plan["capture_requires_sealed_policy_choices"] is True
            and all(lock[name] is False for name in ("model_fit_authorized", "observed_read_authorized", "scoring_authorized")),
            "successor_published_plan_scope")
    return plan


def run(action: str, *, project: Path, source: Path, paths: EvidencePaths, owner_request: Path,
        request_sha256: str, expected_tree: str, expected_runtime: str,
        legacy_inventory: Path | None = None, expected_lock_sha256: str | None = None) -> dict:
    """Inspect or publish prospective roles, or verify a pinned lock from later reviewed code."""
    require(action in ("inspect", "lock", "verify"), "successor_action")
    if action == "verify":
        digest(expected_lock_sha256)
    project = project.expanduser().resolve(strict=True)
    with project_lock(project):
        identity = source_guard(source, expected_tree, expected_runtime)
        store = registry.ObjectStore()
        request, request_pin = _read(store, owner_request, request_sha256)
        recorded = _request(request)
        pins = request["evidence_sha256"]
        original, original_membership, history, ancestry, objects = _historical_context(project, paths.experiment, pins["experiment"], store)
        marker = registry.decode(store.objects[pins["experiment"]])
        original_cohort_pin = digest(marker["original_cohort_sha256"])
        consumed = _consumed(paths, pins, original, ancestry, store)
        claim = registry.decode(store.objects[pins["consumed_claim"]])
        require(claim["held_cohort_sha256"] == original_cohort_pin, "successor_consumed_original_cohort")
        calibration = _calibration(paths, pins, original, original_cohort_pin, store)
        counts = screen.read_screen(paths.screen, pins["screen"], store)
        require(recorded >= counts.generated_at.astimezone(timezone.utc).date(), "successor_owner_confirmation_predates_screen")
        candidates = {row["raw_sha256"]: {**row, "role": "successor_candidate"} for row in counts.rows.values()
                      if row["exclusion"] is None}
        excluded = [row for row in counts.rows.values() if row["exclusion"] is not None]
        historical = screen.historical_clocks(counts, history, objects, original_cohort_pin, ancestry[0], store)
        original_roles = {raw: ("observed_consumed" if row["cohort_role"] == "final_test" else row["cohort_role"])
                          for row in original["outings"] for raw in row["raw_sha256"]}
        require(all(row["role"] == original_roles.get(raw, "development_linked") for raw, row in historical.items()),
                "successor_screen_historical_role_mismatch")
        screened_out = {row["raw_sha256"]: {**row, "role": "failed_count_gates"} for row in excluded
                        if row["exclusion"] == "failed_count_gates"}
        exposure = exposure_snapshot(project, history, set(candidates), store)
        legacy_pins = request["legacy_development"]
        legacy_inventory = legacy_inventory or project / "outputs/diagnostics/data/expanded_corpus_inventory_v0121/mcap_inventory.csv"
        session_map = project / "config/private/mcap_sessions.private.json"
        legacy = screen.legacy_clocks(session_map, legacy_inventory, legacy_pins, store) if legacy_pins else {}
        prior = _older_exposures(request)
        require(not candidates.keys() & (historical.keys() | screened_out.keys() | legacy.keys() | prior.keys()),
                "successor_prior_recording_overlap")
        outings = _holdouts(request["session_declaration"], candidates, counts.registrations, history, original_membership)
        table, pending = _session_pairs(candidates, {**prior, **legacy, **historical, **screened_out},
                                        request["session_pair_resolutions"])
        output = project / LOCATION / original_cohort_pin
        seal = output.with_suffix(".sha256")
        inputs = [owner_request, *vars(paths).values(), session_map, legacy_inventory]
        registry.separate_output(output, inputs)
        require(subprocess.run(["git", "-C", str(project), "check-ignore", "--no-index", "--quiet", str(output)],
                               capture_output=True).returncode == 0, "successor_gitignored_lock_required")
        report = {"lock_directory_private": str(output), "candidate_outings": len(outings),
                  "complete_condition_frames": sum(o["counts"]["eligible_frame_count"] for o in outings),
                  "calibration_subsets": len(calibration["subsets"]), "screen_exclusions": len(excluded),
                  "legacy_excluded_recordings": len(legacy), "clock_pairs_checked": len(table)}
        if pending or not legacy:
            require(action == "inspect", "successor_metadata_evidence_pending_run_inspect")
            return {"status": "a2_successor_holdout_evidence_pending", **report,
                    "legacy_recording_evidence_required": not legacy, "unresolved_session_pairs_private": pending}
        creator = _creator(identity)
        locked = os.path.lexists(output)
        if locked or action == "verify":
            published, published_pin = _published(output, seal, expected_lock_sha256)
            require(published["owner_request_sha256"] == request_pin, "successor_published_owner_request_mismatch")
            creator = _creator(published["source"])
        else:
            published = None
        plan = {"revision": REVISION, "owner_request_sha256": request_pin, "screen_bundle_sha256": pins["screen"],
                "screen_receipt_sha256": counts.receipt_sha256, "screen_corpus_sha256": counts.corpus_sha256,
                "original_cohort_sha256": original_cohort_pin, "original_experiment_sha256": pins["experiment"],
                "historical_registry_chain_sha256": ancestry, "consumed_holdouts": consumed,
                "calibration": calibration, "outings": outings, "excluded_screen_recordings": excluded,
                "reviewed_legacy_exclusions": {"evidence_sha256": legacy_pins,
                    "evidence_bytes": {role: len(store.objects[pin]) for role, pin in legacy_pins.items()},
                    "recordings": list(legacy.values())},
                "additional_prior_exclusions": list(prior.values()), "historical_recordings": list(historical.values()),
                "session_pair_threshold_ns": screen.NEAR_GAP_NS, "session_pair_evidence": table,
                "project_exposure_at_creation": exposure if published is None else published["project_exposure_at_creation"],
                "session_evidence_status": cohort.EVIDENCE_STATUS, "capture_requires_sealed_policy_choices": True, "source": creator}
        plan_raw = experiment.encoded(plan)
        lock_raw = experiment.encoded({"revision": REVISION, "status": "a2_successor_holdout_locked",
            "plan_sha256": registry.sha(plan_raw), "original_cohort_sha256": original_cohort_pin,
            "observed_outings": len(outings), "owner_request_sha256": request_pin,
            "model_fit_authorized": False, "observed_read_authorized": False, "scoring_authorized": False})
        lock_pin = registry.sha(lock_raw)
        documents = {DECLARATION: store.objects[request_pin], PLAN: plan_raw, LOCK: lock_raw}
        equal(source_guard(source, expected_tree, expected_runtime), identity, "successor_source_changed")
        if locked:
            require(published_pin == lock_pin, "successor_lock_does_not_replay")
            _locked(output, documents)
        elif action == "lock":
            registry._private_output(project, output, inputs)
            if not output.parent.exists():
                output.parent.mkdir(mode=0o700)
                registry._fsync_directory(output.parent.parent)
            require(output.parent.resolve() == output.parent, "successor_lock_parent_symlink")
            seal_raw = (lock_pin + "\n").encode()
            with TemporaryDirectory(prefix=".successor-", dir=output.parent) as temp:
                staging = Path(temp) / "lock"
                staging.mkdir(mode=0o700)
                for name, raw in documents.items():
                    _write(staging / name, raw)
                registry._fsync_directory(staging)
                equal(exposure_snapshot(project, history, set(candidates), store), exposure, "successor_exposure_scan_changed")
                require(not os.path.lexists(output), "successor_lock_destination_appeared")
                if os.path.lexists(seal):
                    require(_private_bytes(seal) == seal_raw, "successor_cannot_replace_original_lock")
                else:
                    staged_seal = Path(temp) / "seal"
                    _write(staged_seal, seal_raw)
                    os.link(staged_seal, seal)
                    registry._fsync_directory(output.parent)
                os.rename(staging, output)
                registry._fsync_directory(output.parent)
                locked = True
        else:
            require(not os.path.lexists(seal) or _private_bytes(seal) == (lock_pin + "\n").encode(),
                    "successor_cannot_replace_original_lock")
        return {"status": "a2_successor_holdout_locked" if locked else "a2_successor_holdout_metadata_ready",
                **report, "plan_sha256": registry.sha(plan_raw), "lock_sha256": lock_pin if locked else None,
                "verifier_source": identity if action == "verify" else None}
