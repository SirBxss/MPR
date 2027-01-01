"""Blind capture and paired scoring for the locked successor budget study."""

from dataclasses import dataclass
from io import BytesIO
import os
from pathlib import Path
import re
import stat
import subprocess
from zipfile import ZipFile

from ..domain import a2_matched_budget as budget, a2_successor_observed as observed
from ..domain.artifact_registry import digest, keys, require
from ..io import a2_budget_pilot as reader, a2_matched_budget as metadata
from ..io import a2_successor_choices as selection, a2_successor_holdout as holdout, a2_successor_screen as screen
from ..io import artifact_registry as registry, development_experiment as experiment
from ..io import recording_decode_check as decoder
from ..io.a2_successor_exposure import exposure_snapshot
from ..io.a2_successor_reservation import reserved_raws
from ..io.numeric_export_inputs import equal, read_bytes
from ..io.recording_ingestion import file_state
from ..io.recording_readiness_resources import check_configuration
from . import a2_blind_handoff as blind, a2_model_roster, a2_successor_budget
from .development_experiment import project_lock, source_guard
from .numeric_export import _resources, _sync_directory

PLAN = "successor_observed_plan.private.json"
CUSTODY_TEMPLATE = "custody_attestation_template.private.json"
MANIFEST = "successor_observed_archives.private.json"
RESULT = "successor_observed_results.private.json"
CAPTURE_CLAIM = "capture_claim.private.json"
SCORE_CLAIM = "score_claim.private.json"
LEDGER = Path("data/catalog/private/a2_successor_observed_attempts")
READY = "a2_successor_observed_plan_ready"
CAPTURED = "a2_successor_observed_archives_sealed"
COMPLETE = "a2_successor_observed_scoring_complete"


@dataclass(frozen=True)
class Prepared:
    report: dict
    choices: selection.Choices
    recordings: tuple[blind.Recording, ...]
    watched: dict
    history: dict
    raws: set[str]


def _recordings(store, capture, screen_path):
    screen_path = experiment.metadata_path(screen_path)
    pin = capture["screen_bundle_sha256"]
    screened = screen.read_screen(screen_path, pin, store)
    equal(screened.receipt_sha256, capture["screen_receipt_sha256"], "successor_capture_screen_receipt")
    equal(screened.corpus_sha256, capture["screen_corpus_sha256"], "successor_capture_screen_corpus")
    recordings = []
    payload, state = read_bytes(screen_path, 64 * 1024**2)
    require(store.watch(screen_path, payload, state) == pin, "successor_capture_screen_digest")
    with ZipFile(BytesIO(payload)) as archive:
        for locked in capture["outings"]:
            oid = locked["outing_id"]
            require(re.fullmatch(r"successor_outing_[0-9]{3}", oid) is not None, "successor_capture_outing_id")
            row = screened.rows[locked["folder"]]
            require(row["exclusion"] is None, "successor_capture_screen_eligibility")
            fields = ("capture_identity", "screen_members", "predecessor_sha256", "raw_sha256", "counts")
            equal({key: row[key] for key in fields}, {key: locked[key] for key in fields},
                  "successor_capture_screen_recording")
            predecessors = {}
            for name, member in row["screen_members"].items():
                raw = archive.read(member)
                require(registry.sha(raw) == row["predecessor_sha256"][name], "successor_capture_predecessor_digest")
                predecessors[name] = registry.decode(raw)
            identity, = predecessors["registration/registration.json"]["recordings"]
            inventory, = predecessors["inventory.json"]["recordings"]
            decode, = predecessors["decode.json"]["recordings"]
            ready, = predecessors["readiness.json"]["recordings"]
            equal(identity, locked["capture_identity"], "successor_capture_registered_identity")
            require(all(r["raw_sha256"] == identity["raw_sha256"] and r["size_bytes"] == identity["size_bytes"]
                        and r["recording_id"] == identity["recording_id"] and r["status"] == "complete"
                        for r in (inventory, decode, ready)) and ready["recorded_input_causality_checked"] is True,
                    "successor_capture_recording_lineage")
            recordings.append(blind.Recording(oid, identity, row["predecessor_sha256"],
                                               inventory["inventory"], decode["decode_check"], ready))
    return tuple(recordings)


def _prepare(project, study, original, screen_path, output, current, pins):
    cohort, lock, capture_pin = (pins[k] for k in ("cohort", "lock", "holdout_plan"))
    capture = holdout.published_plan(project, cohort, lock, capture_pin)
    raws = {digest(row["raw_sha256"]) for row in capture["outings"]}
    require(len(raws) == len(capture["outings"]) == observed.PROTOCOL["required_observed_outings"]
            and len({row["outing_id"] for row in capture["outings"]}) == len(raws)
            and len({row["session_id_private"] for row in capture["outings"]}) == len(raws)
            and all(row["cohort_role"] == "final_test" for row in capture["outings"])
            and raws <= reserved_raws(project), "successor_capture_reserved_outings")
    store = registry.ObjectStore()
    _, _, history, ancestry, _ = holdout._historical_context(
        project, original / "experiment.json", capture["original_experiment_sha256"], store)
    equal(ancestry, capture["historical_registry_chain_sha256"], "successor_capture_original_history")
    require(not raws.intersection(row["raw_sha256"] for row in history["records"]), "successor_capture_history_overlap")
    exposure = exposure_snapshot(project, history, raws, registry.ObjectStore())
    recordings = _recordings(store, capture, screen_path)
    store.unchanged()
    watched = {path: state for path, (_, state) in store.states.items()}
    choices = selection.load(project, study, pins["choices"], pins["selection_plan"], capture, lock, capture_pin, watched)
    a2_model_roster._check_runtime(current["consumer_runtime_versions"], choices.identity["source"]["consumer_runtime_versions"])
    registry.separate_output(output, [study, original, screen_path, project / holdout.LOCATION, *(rec.path for rec in recordings)])
    report = {"status": READY, "protocol": observed.PROTOCOL, "a2_selection_protocol": a2_successor_budget.PROTOCOL,
              "pins": pins, "source": current, "original_experiment_sha256": capture["original_experiment_sha256"],
              "experiment_registry_sha256": ancestry[-1], "project_exposure": exposure,
              "recordings": [{"outing_id": rec.outing_id, **rec.identity, "predecessor_sha256": rec.predecessor_sha256}
                             for rec in recordings],
              "model_roster": choices.roster, "unavailable_selector_trials": choices.unavailable,
              "policy_points": choices.points, "observed_outcomes_opened": False}
    return Prepared(report, choices, recordings, watched, history, raws)


def _recheck(project, guarded, prepared):
    equal(guarded(), prepared.report["source"], "successor_observed_source_changed")
    require(all(file_state(path) == old for path, old in prepared.watched.items()), "successor_observed_inputs_changed")
    report = prepared.report
    pins = report["pins"]
    holdout.published_plan(project, pins["cohort"], pins["lock"], pins["holdout_plan"])
    require(prepared.raws <= reserved_raws(project), "successor_observed_reservations_changed")
    equal(exposure_snapshot(project, prepared.history, prepared.raws, registry.ObjectStore()),
          report["project_exposure"], "successor_observed_exposures_changed")


def _raw_states(recordings):
    states = {}
    for rec in recordings:
        path = rec.path
        require(path.is_absolute() and path.resolve(strict=True) == path, "successor_capture_registered_path")
        states[path] = file_state(path)
        require(states[path][2] == rec.identity["size_bytes"], "successor_capture_registered_size")
    return states


def _claim(project, name, lock, record):
    ledger = project / LEDGER
    require(ledger.resolve() == ledger, "successor_observed_private_ledger")
    ledger.mkdir(mode=0o700, exist_ok=True)
    blind._write_private(ledger / f"{lock}-{name}", record)


def _template(plan_pin):
    return {"revision": blind.CUSTODY_REVISION, "approved_plan_sha256": plan_pin,
            "attestations": dict.fromkeys(sorted(metadata.ATTESTATIONS), False),
            "custodian": {"name": "", "role": ""}, "reviewed_at_utc": "",
            "evidence_references": [], "custodian_is_also_developer": True}


def _spec(output, rec, entry, watched):
    oid = rec.outing_id
    keys(entry, metadata.ARCHIVE_FIELDS)
    groups = {rec.identity["recording_id"]: rec.identity["raw_sha256"]}
    equal(entry["raw_sha256_by_recording"], groups, "successor_observed_recording_binding")
    require(entry["outing_id"] == oid and entry["numeric_path"] == f"{oid}/residuals.npz"
            and entry["row_manifest_path"] == f"{oid}/conditioned_rows.private.json",
            "successor_observed_archive_location")
    archive = experiment.resolve(output, entry["numeric_path"])
    require(stat.S_IMODE(archive.stat().st_mode) == 0o600, "successor_observed_private_archive_mode")
    watched[archive] = file_state(archive)
    rows = metadata.pinned(output / entry["row_manifest_path"], entry["row_manifest_sha256"], watched)
    metadata._validate_rows(rows, groups, entry)
    return reader.Outing(oid, entry["producer_receipt_sha256"], archive, digest(entry["numeric_sha256"]),
                         entry["geometry_profile_count"], rows)


def _contexts(spec, watched):
    conditions, state = reader.open_accepted_outing(spec, labels=False)
    require(state == watched[spec.archive], "successor_observed_covariate_archive_changed")
    return observed.context_plan(spec, conditions)


def _capture(project, output, guarded, prepared, plan_pin, custody, custody_pin):
    require(not any(os.path.lexists(output / name) for name in (CAPTURE_CLAIM, MANIFEST, blind.CUSTODY_RECORD)),
            "successor_capture_attempt_already_started")
    facts, raw_custody = blind._approved_custody(custody, custody_pin, plan_pin, prepared.watched)
    raw_states = _raw_states(prepared.recordings)
    _resources(output, initial=True)
    decoder.check_dependencies()
    import lz4.frame  # noqa: F401
    import zstandard  # noqa: F401
    check_configuration(output)
    producer = {"protocol": observed.PROTOCOL, "pins": prepared.report["pins"], "approved_plan_sha256": plan_pin,
                "custody_attestation_sha256": custody_pin, "source": prepared.report["source"]}
    _recheck(project, guarded, prepared)
    done = {}
    _claim(project, CAPTURE_CLAIM, producer["pins"]["lock"], producer)
    try:
        blind._write_private(output / CAPTURE_CLAIM, producer)
        blind._write_private(output / blind.CUSTODY_RECORD, raw_custody)
        for rec in prepared.recordings:
            print("Capturing", rec.outing_id, flush=True)
            candidates = blind._capture(rec, output, raw_states[rec.path])
            entry = blind._archive(rec, candidates, output, producer, require_eligible=False)
            del candidates
            spec = _spec(output, rec, entry, prepared.watched)
            contexts, _ = _contexts(spec, prepared.watched)
            done[rec.outing_id] = {"archive": entry, "contexts": contexts}
        _recheck(project, guarded, prepared)
        require(all(file_state(path) == old for path, old in raw_states.items()), "successor_capture_raw_changed")
        manifest = {"status": CAPTURED, "producer": producer, "attestations": facts, "outings": done}
        blind._write_private(output / MANIFEST, manifest)
    except (Exception, KeyboardInterrupt) as error:
        blind._write_private(output / "capture_failure.private.json",
                             {"completed_outings": list(done), "reason": str(error), "error_type": type(error).__name__})
        raise
    return {"status": CAPTURED, "manifest_sha256": experiment.sha(output / MANIFEST),
            "selected_sequences": {oid: len(row["contexts"]["selected_sequences"]) for oid, row in done.items()}}


def _archives(output, prepared, plan_pin, manifest_pin):
    watched = prepared.watched
    manifest = metadata.pinned(output / MANIFEST, manifest_pin, watched)
    claim = metadata.pinned(output / CAPTURE_CLAIM, experiment.sha(output / CAPTURE_CLAIM), watched)
    equal(manifest["producer"], claim, "successor_observed_capture_claim")
    require(manifest["status"] == CAPTURED and claim["approved_plan_sha256"] == plan_pin,
            "successor_observed_capture_plan_binding")
    equal(claim["protocol"], observed.PROTOCOL, "successor_observed_capture_protocol")
    equal(claim["pins"], prepared.report["pins"], "successor_observed_capture_pins")
    equal(claim["source"], prepared.report["source"], "successor_observed_capture_source")
    facts, _ = blind._approved_custody(output / blind.CUSTODY_RECORD, claim["custody_attestation_sha256"], plan_pin, watched)
    equal(manifest["attestations"], facts, "successor_observed_capture_attestations")
    require(set(manifest["outings"]) == {rec.outing_id for rec in prepared.recordings}, "successor_observed_capture_roster")
    seen = {e["files"]["numeric/residuals.npz"] for e in prepared.history["events"] if e["kind"] == "archive"}
    holdings = {}
    for rec in prepared.recordings:
        oid = rec.outing_id
        item = manifest["outings"][oid]
        entry = item["archive"]
        spec = _spec(output, rec, entry, watched)
        require(spec.numeric_sha256 not in seen, "successor_observed_archive_identity_reused")
        seen.add(spec.numeric_sha256)
        receipt = metadata.pinned(output / oid / "producer_receipt.private.json", spec.archive_sha256, watched)
        equal({key: receipt[key] for key in claim}, claim, "successor_observed_producer_binding")
        equal(receipt["archive"], {key: value for key, value in entry.items() if key != "producer_receipt_sha256"},
              "successor_observed_producer_archive")
        equal(receipt["predecessor_sha256"], rec.predecessor_sha256, "successor_observed_producer_predecessors")
        require(receipt["outing_id"] == oid and receipt["raw_hash_verified"] is True
                and receipt["preserved_readiness_matched"] is True and receipt["conditioned_profile_count"] == spec.row_count,
                "successor_observed_producer_receipt")
        plan, sequences = _contexts(spec, watched)
        equal(plan, item["contexts"], "successor_observed_contexts_or_anchor_changed")
        equal(plan["eligible_sequences"], receipt["eligible_sequences"], "successor_observed_eligibility_changed")
        holdings[oid] = spec, plan, sequences
    return holdings


def _scores(spec, contexts, sequences, points, watched):
    if not sequences:
        return {"support": contexts, "policies": {}}
    block, state = reader.open_accepted_outing(spec, labels=True)
    require(watched[spec.archive] == state, "successor_observed_labelled_archive_changed")
    unique = {tuple(point): point for point in points.values()}
    losses = budget.observed_outing(block.y, block.x[:, 0], sequences, unique,
                                    nominal_anchor=contexts["nominal_tracking_anchor"])
    return {"support": contexts, "policies": {key: losses[tuple(point)] for key, point in points.items()}}


def _score(project, output, guarded, prepared, plan_pin, manifest_pin):
    require(not any(os.path.lexists(output / name) for name in (SCORE_CLAIM, RESULT)), "successor_observed_score_already_started")
    holdings = _archives(output, prepared, plan_pin, manifest_pin)
    capture_pin = experiment.sha(output / CAPTURE_CLAIM)
    metadata.pinned(project / LEDGER / f"{prepared.report['pins']['lock']}-{CAPTURE_CLAIM}", capture_pin, prepared.watched)
    _recheck(project, guarded, prepared)
    identity = {"protocol": observed.PROTOCOL, "pins": prepared.report["pins"], "approved_plan_sha256": plan_pin,
                "manifest_sha256": manifest_pin, "capture_claim_sha256": capture_pin}
    rows = {}
    _claim(project, SCORE_CLAIM, identity["pins"]["lock"], identity)
    try:
        blind._write_private(output / SCORE_CLAIM, identity)
        for oid, (spec, contexts, sequences) in holdings.items():
            print("Scoring", oid, flush=True)
            rows[oid] = _scores(spec, contexts, sequences, prepared.choices.points, prepared.watched)
            blind._write_private(output / f"{oid}_scores.private.json", {"identity": identity, **rows[oid]})
        _recheck(project, guarded, prepared)
        summary = observed.summarize(prepared.choices.trials, rows, prepared.choices.roster,
                                     a2_successor_budget.PROTOCOL["observed_comparisons"])
        supported = sum(bool(outing["policies"]) for outing in rows.values())
        coverage = {"supported_outings": supported, "unavailable_selector_trials": len(prepared.choices.unavailable),
                    "admitted_comparison_complete": supported == len(prepared.recordings) and not prepared.choices.unavailable}
        blind._write_private(output / RESULT, {"status": COMPLETE, "identity": identity, "outings": rows,
                                               "coverage": coverage, **summary})
    except (Exception, KeyboardInterrupt) as error:
        blind._write_private(output / "scoring_failure.private.json",
                             {"completed_outings": list(rows), "reason": str(error), "error_type": type(error).__name__})
        raise
    return {"status": COMPLETE, "result_sha256": experiment.sha(output / RESULT),
            **coverage, "primary_status": summary["primary"]["status"],
            "primary_signal": summary["primary"]["descriptive_efficiency_signal"]}


def run(action, *, project, study, original, screen_path, output, expected_tree, expected_runtime, pins,
        approved_plan=None, custody=None, custody_pin=None, manifest_pin=None):
    require(action in ("plan", "capture", "score"), "successor_observed_action")
    project, output = experiment.metadata_path(project), experiment.metadata_path(output)
    private = project / "outputs/diagnostics/private"
    require(output.is_relative_to(private) and private != output
            and subprocess.run(["git", "-C", str(project), "check-ignore", "--no-index", "--quiet", str(output)],
                               capture_output=True).returncode == 0, "successor_observed_private_output")
    guarded = lambda: source_guard(project, expected_tree, expected_runtime)
    with project_lock(project):
        prepared = _prepare(project, study, original, screen_path, output, guarded(), pins)
        if action == "plan":
            _raw_states(prepared.recordings)
            _recheck(project, guarded, prepared)
            output.mkdir(mode=0o700)
            blind._write_private(output / PLAN, prepared.report)
            pin = experiment.sha(output / PLAN)
            blind._write_private(output / CUSTODY_TEMPLATE, _template(pin))
            return {"status": READY, "plan_sha256": pin, "outings": len(prepared.recordings),
                    "roster_rows": len(prepared.choices.roster), "unique_policy_points": len({tuple(p) for p in prepared.choices.points.values()})}
        require(stat.S_IMODE(output.stat().st_mode) == 0o700, "successor_observed_private_output_mode")
        equal(metadata.pinned(output / PLAN, approved_plan, prepared.watched), prepared.report, "successor_observed_approved_plan")
        if action == "capture":
            return _capture(project, output, guarded, prepared, approved_plan, custody, custody_pin)
        return _score(project, output, guarded, prepared, approved_plan, manifest_pin)
