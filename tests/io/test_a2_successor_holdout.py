"""Regressions for prospective raw-free successor holdout admission and replay."""

from collections import Counter
from copy import deepcopy
import csv
from dataclasses import asdict
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from lane_residuals.domain import a2_matched_budget as budget, generic_cohort as cohort, numeric_export as numeric
from lane_residuals.domain.independent_outing_intake import OutingEligibilityEvidence, evaluate_outing_eligibility
from lane_residuals.io import a2_matched_budget as held, a2_successor_holdout as api, a2_successor_screen as screen
from lane_residuals.io import artifact_registry as registry, development_experiment as experiment
from tests.workflows import test_numeric_export as native

SECOND = 10**9


def write(path: Path, value: dict) -> str:
    raw = experiment.encoded(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return registry.sha(raw)


class SuccessorHoldoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = []
        for start in (1200, 6200):
            source = native.NumericExportTests()
            cls.addClassCleanup(source.doCleanups)
            source.setUp()
            fixture = source.fixture
            fixture.raw = fixture.root / f"synthetic-{start}" / "input.mcap"
            fixture.raw.parent.mkdir()
            source.prepare(times=tuple(start * SECOND + j * 250_000_000 for j in range(501)))
            paths = (fixture.directory / "registration.json", fixture.directory / "source_specification.json",
                     fixture.args.preserved_inventory_report, fixture.args.preserved_decode_report,
                     source.arguments.preserved_readiness_report)
            metadata = dict(zip(screen.LINEAGE.values(), (p.read_bytes() for p in paths)))
            metadata.update({"source_specification.json": fixture.source.read_bytes(), "run.log": b"synthetic\n"})
            registration = json.loads(paths[0].read_bytes())["recordings"][0]
            cls.sources.append((source, registration, metadata))
            fixture.raw.unlink()
        producer = cls.sources[0][0].ready["runtime_source_sha256"]
        reviewed = patch.object(registry.policy, "REVIEWED_NUMERIC_PRODUCERS", (*registry.policy.REVIEWED_NUMERIC_PRODUCERS, producer))
        reviewed.start()
        cls.addClassCleanup(reviewed.stop)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "project"
        self.private = self.project / "data/catalog/private"
        self.private.mkdir(parents=True)
        self.configuration = self.project / "config/private"
        self.configuration.mkdir(parents=True)
        subprocess.run(["git", "-C", str(self.project), "init", "-q"], check=True)
        (self.project / ".gitignore").write_text("data/\n")
        self.paths = api.EvidencePaths(self.root / "accepted_experiment/experiment.json", self.root / "budget.json",
                                       self.root / "claim.json", self.root / "held.json", self.root / "screen.zip")
        self.request_path = self.root / "request.json"
        self.original = self.private / "original"
        self.original_registry = self.private / "old_registry/registry.json"
        self.children = [self.private / f"registry_{index}/registry.json" for index in (1, 2)]
        self.historic = [{"raw_sha256": [str(i + 1) * 64], "session_id_private": f"old-{i}",
                          "outing_id": f"outing_{i:03d}", "cohort_role": "development" if i < 7 else "final_test"}
                         for i in range(9)]
        self.source_identity = {"consumer_git_tree": "a" * 40, "consumer_runtime_source_sha256": "b" * 64,
                                "consumer_git_commit": "c" * 40, "consumer_runtime_versions": {"python": "3.12.0"}}
        mocked = patch.object(api, "source_guard", side_effect=lambda *args: dict(self.source_identity))
        mocked.start()
        self.addCleanup(mocked.stop)
        self.request = {"revision": api.REVISION, "study": "matched_whole_outing_budgets",
            "owner_statement": {"recorded_on": "2020-01-02", "basis_private": "Synthetic owner confirmation.",
                "distinct_from_one_another": True, "distinct_from_previously_used_drives": True},
            "session_declaration": self.declaration([{"raw_sha256": [identity["raw_sha256"]],
                "session_id_private": f"new-{index}", "separate_physical_session": True}
                for index, (_, identity, _) in enumerate(self.sources)]),
            "legacy_development": self.legacy_inventory(), "other_previously_used_recordings": [], "session_pair_resolutions": []}
        self.historical_evidence()

    @staticmethod
    def declaration(outings):
        return {"contract_revision": cohort.DECLARATION_REVISION, "purpose": "owner_declared_physical_session_membership",
                "evidence_status": cohort.EVIDENCE_STATUS, "declaration_text_private": "Synthetic outings.",
                "independence_basis_private": "Synthetic owner basis.", "outings": outings}

    def legacy_inventory(self, overlapping_raw=None, *, recording_count=67):
        rows = []
        mapping = {}
        for index in range(recording_count):
            name = f"legacy_{index}.MCAP" if index == 0 else f"legacy_{index}.mcap"
            mapping[name] = "legacy-donor"
            start = (30_000 + 200 * index) * SECOND
            raw = overlapping_raw if index == 0 and overlapping_raw else f"{100+index:064x}"
            rows.append({"mcap_basename_private": name, "drive_map_covered": True, "sha256": raw,
                "first_estimate_source_time_ns_private": start, "last_estimate_source_time_ns_private": start + 120 * SECOND,
                "internal_start_log_time_ns_private": start, "internal_end_log_time_ns_private": start + 120 * SECOND})
        path = self.project / "outputs/diagnostics/data/expanded_corpus_inventory_v0121/mcap_inventory.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return {"session_map": write(self.configuration / "mcap_sessions.private.json", mapping),
                "inventory": registry.sha(path.read_bytes())}

    def historical_evidence(self, *, changed_clock=None, mutation=None):
        self.historical_rows, records, events = [], [], []
        objects = self.children[-1].parent / "objects"
        objects.mkdir(parents=True, exist_ok=True)
        def add(value):
            raw = experiment.encoded(value)
            pin = registry.sha(raw)
            (objects / pin).write_bytes(raw)
            return pin
        object_pins = set()
        for index, outing in enumerate(self.historic):
            folder = outing["outing_id"]
            raw, = outing["raw_sha256"]
            reg = {"raw_sha256": raw, "size_bytes": 100, "canonical_path_private": f"/offline/{folder}/input.mcap"}
            reg_pin = add({"recordings": [reg]})
            start = (15_000 + 200 * index) * SECOND
            clocks = changed_clock[1] if changed_clock and changed_clock[0] == index else {
                "source_interval_ns": [start, start + 120 * SECOND], "log_interval_ns": [start, start + 120 * SECOND]}
            log = clocks["log_interval_ns"]
            source = clocks["source_interval_ns"]
            row = {"raw_sha256": raw, "status": "complete"}
            inv = add({"registration_sha256": reg_pin, "recordings": [{**row, "inventory": {"advertised_statistics":
                {"log_start_ns_decimal": str(log[0]), "log_end_ns_decimal": str(log[1])} if log else {}}}]})
            ready = add({"registration_sha256": reg_pin, "recordings": [{**row, "readiness": {"source_clock_order": {"estimate":
                {"minimum_timestamp_ns_decimal": str(source[0]) if source else None,
                 "maximum_timestamp_ns_decimal": str(source[1]) if source else None}}}}]})
            object_pins.update((reg_pin, inv, ready))
            events.append({"kind": "registration", "files": {"registration.json": reg_pin},
                           "reports": [{"role": "inventory", "sha256": inv}, {"role": "readiness", "sha256": ready}]})
            records.append({"raw_sha256": raw, "size_bytes": 100, "canonical_paths_private": [reg["canonical_path_private"]],
                            "source_locators": [], "session_link_conflict": False, "linked_development_exclusion": False,
                            "permanent_development_reservation": False, "complete_publication_observed": False})
            self.historical_rows.append({"folder": folder, "state": "historical_readiness_verified", "relative_mcap": f"{folder}/input.mcap",
                "size_bytes": 100, "raw_sha256": raw, "readiness_sha256": ready, "advertised_log_interval_ns": log or [None, None],
                "role": outing["cohort_role"] if index < 7 else "observed_consumed"})
        original = {"events": events, "objects_sha256": sorted(object_pins), "records": records, "contract_revision": registry.policy.REVISION}
        self.history_pin = original_pin = write(self.original_registry, original)
        chain = []
        previous, current = original_pin, original
        for index, child in enumerate(self.children):
            current = {**current, "parent_registry_sha256": previous,
                       "events": [*current["events"], {"kind": "unrelated_evidence", "index": index}]}
            if mutation and index == 1:
                mutation(current)
            previous = write(child, current)
            chain.append({"directory": str(child.parent), "sha256": previous})
        self.history = current
        declaration_pin = write(self.original / "session_declaration.json", self.declaration(
            [{"raw_sha256": row["raw_sha256"], "session_id_private": row["session_id_private"], "separate_physical_session": True}
             for row in self.historic]))
        manifest_pin = write(self.original / "cohort_manifest.json", {})
        self.cohort_pin = cohort_pin = write(self.original / "cohort.json", {"contract_revision": cohort.REVISION, "status": "complete",
            "roles_assigned": True, "cohort_lock_created": True, "registry_sha256": original_pin, "manifest_sha256": manifest_pin,
            "session_declaration_sha256": declaration_pin, "outings": self.historic})
        request = dict.fromkeys(experiment.REQUEST_FIELDS)
        request.update(contract_revision=experiment.REVISION, expected_cohort_sha256=cohort_pin,
            expected_original_registry_sha256=original_pin, expected_export_receipt_sha256="1" * 64,
            archive_sha256=["2" * 64], descendants=chain, cohort_directory=str(self.original),
            original_registry_directory=str(self.original_registry.parent))
        request_pin = write(self.paths.experiment.with_name("request.json"), request)
        experiment_pin = write(self.paths.experiment, {"original_cohort_sha256": cohort_pin, "original_registry_sha256": original_pin,
            "latest_registry_sha256": previous, "request_sha256": request_pin})
        self.budget_plan = {"protocol": budget.PROTOCOL, "held_outcomes_opened": False,
            "identity": {"original_experiment_sha256": experiment_pin, "held_cohort_sha256": cohort_pin},
            "labelled_calibration_outings": [r["outing_id"] for r in self.historic[:5]],
            "development_query_outings": [r["outing_id"] for r in self.historic[:6]],
            "excluded_prior_outer_outing": self.historic[6]["outing_id"], "catalogue": [[0., 0.]], "contexts": [{}]}
        budget_pin = write(self.paths.budget_plan, self.budget_plan)
        self.manifest = {"revision": held.HELD_REVISION, "cohort_sha256": cohort_pin, "target": experiment.PROTOCOL["target"],
                         "attestations": dict.fromkeys(held.ATTESTATIONS, True), "registry_descendants": [],
                         "outings": [{"outing_id": row["outing_id"], "raw_sha256_by_recording": {"old": row["raw_sha256"][0]}}
                                     for row in self.historic[-2:]]}
        self.claim = {"protocol": {"revision": "a2-held-intact-window-policy-comparison-v1"},
                      "held_cohort_sha256": cohort_pin, "exposure_registry": {"checked_registry_sha256": previous}}
        self.request["evidence_sha256"] = {"experiment": experiment_pin, "budget_plan": budget_pin, "screen": self.screen_bundle()}
        self.pin_consumed()
        self.output = self.project / api.LOCATION / cohort_pin

    def pin_consumed(self):
        manifest_pin = write(self.paths.consumed_manifest, self.manifest)
        self.claim.update(held_manifest_sha256=manifest_pin)
        claim_pin = write(self.paths.consumed_claim, self.claim)
        self.request["evidence_sha256"].update(consumed_manifest=manifest_pin, consumed_claim=claim_pin)

    def screen_bundle(self, *, mutate=None):
        files, attempts = {}, []
        corpus_rows = deepcopy(self.historical_rows)
        rows = [{**item, "screen_status": item["state"]} for item in corpus_rows]
        for _, identity, metadata in self.sources:
            path = Path(identity["canonical_path_private"])
            folder = path.parent.name
            prefix = f"attempts/{folder}/attempt_0001/"
            inventory = json.loads(metadata[screen.LINEAGE["inventory.json"]])["recordings"][0]["inventory"]["advertised_statistics"]
            item = {"folder": folder, "state": "needs_screening", "relative_mcap": f"{folder}/{path.name}",
                    "size_bytes": identity["size_bytes"],
                    "advertised_log_interval_ns": [inventory["log_start_ns_decimal"], inventory["log_end_ns_decimal"]]}
            science = json.loads(metadata[screen.LINEAGE["readiness.json"]])["recordings"][0]["readiness"]
            clocks = science["source_clock_order"]["estimate"]
            duration = int(clocks["maximum_timestamp_ns_decimal"]) - int(clocks["minimum_timestamp_ns_decimal"])
            support = science["complete_condition_support"]
            frames, sequences = support["frame_count"], support["sequence_count"]
            attempt = {"status": "screen_complete", "folder": folder, "raw_sha256": identity["raw_sha256"],
                       "path_private": str(path), "artifact_sha256": {name: registry.sha(raw) for name, raw in metadata.items()},
                       "one_recording_count_gates": asdict(evaluate_outing_eligibility(
                           OutingEligibilityEvidence(1, duration, True, 501, 0, frames, sequences, frames)))}
            corpus_rows.append(item)
            rows.append({**item, "screen_status": "screen_complete", "attempt": attempt, "attempt_statuses": ["screen_complete"],
                         "latest_preserved_attempt": prefix + screen.ATTEMPT})
            attempts.append((prefix, attempt))
            files.update({prefix + name: raw for name, raw in metadata.items()})
        corpus = {"format": "mpr_existing_recording_screen_v1", "historical_support_verified_without_raw_rehashing": True,
                  "historical_cohort_sha256": self.cohort_pin, "historical_registry_sha256": self.history_pin,
                  "historical_role_counts": {"development": 7, "observed_consumed": 2}, "recordings": corpus_rows, "source": {}}
        report = {"format": "mpr_existing_recording_screen_result_v1", "plan_only": False, "stop_reason": None,
                  "physical_outings_admitted": False, "recordings": rows, "generated_utc": "2020-01-01T10:00:00+00:00", "source": {}}
        if mutate:
            mutate(corpus, report, attempts, files)
        files.update({prefix + screen.ATTEMPT: experiment.encoded(attempt) for prefix, attempt in attempts})
        files[screen.CORPUS] = raw = experiment.encoded(corpus)
        report["corpus_sha256"] = registry.sha(raw)
        report["statuses"] = dict(Counter(r["screen_status"] for r in rows))
        files[screen.SUMMARY] = experiment.encoded(report)
        with ZipFile(self.paths.screen, "w") as archive:
            for name, raw in files.items():
                archive.writestr(name, raw)
            archive.writestr("SHA256SUMS", "".join(f"{registry.sha(raw)}  {name}\n" for name, raw in files.items()))
        return registry.sha(self.paths.screen.read_bytes())

    def execute(self, action, lock_pin=None):
        return api.run(action, project=self.project, source=self.project, paths=self.paths, owner_request=self.request_path,
                       request_sha256=write(self.request_path, self.request), expected_tree=self.source_identity["consumer_git_tree"],
                       expected_runtime=self.source_identity["consumer_runtime_source_sha256"], expected_lock_sha256=lock_pin)

    def test_native_counts_and_replay_from_later_reviewed_source(self):
        previous = (self.original / "cohort.json").read_bytes()
        self.assertEqual(self.execute("inspect")["status"], "a2_successor_holdout_metadata_ready")
        self.assertFalse(self.output.exists())
        report = self.execute("lock")
        self.assertEqual((report["candidate_outings"], report["complete_condition_frames"], report["clock_pairs_checked"]), (2, 1002, 153))
        self.assertEqual(report, self.execute("lock"))
        plan = json.loads((self.output / api.PLAN).read_bytes())
        lock = json.loads((self.output / api.LOCK).read_bytes())
        self.assertEqual(api.published_plan(self.project, self.cohort_pin, report["lock_sha256"], report["plan_sha256"]), plan)
        with self.assertRaisesRegex(ValueError, "successor_published_digest_mismatch"):
            api.published_plan(self.project, self.cohort_pin, report["lock_sha256"], "0" * 64)
        self.assertEqual(len(plan["consumed_holdouts"]["outings"]), 2)
        self.assertEqual(len(plan["reviewed_legacy_exclusions"]["recordings"]), 67)
        self.assertTrue(plan["capture_requires_sealed_policy_choices"])
        self.assertFalse(any(lock[key] for key in ("model_fit_authorized", "observed_read_authorized", "scoring_authorized")))
        self.assertEqual((self.original / "cohort.json").read_bytes(), previous)
        self.source_identity.update(consumer_git_tree="d" * 40, consumer_runtime_source_sha256="e" * 64,
                                    consumer_runtime_versions={"python": "3.12.1"})
        write(self.configuration / "future-valid-unrelated-consent", {**self.sources[0][0].auth, "authorized_raw_sha256": ["d" * 64]})
        verification = self.execute("verify", report["lock_sha256"])
        self.assertEqual(verification["verifier_source"], self.source_identity)
        self.assertEqual(verification["plan_sha256"], report["plan_sha256"])
        with self.assertRaisesRegex(ValueError, "expected_lock_digest_mismatch"):
            self.execute("verify", "0" * 64)

    def test_screen_refuses_missing_rows_wrong_status_changed_gates_and_extra_files(self):
        def wrong_status(_corpus, report, _attempts, _files):
            report["recordings"][-1].update(screen_status="recording_not_local", local_availability="recording_not_local")
        def changed_gates(_corpus, _report, attempts, _files):
            attempts[0][1]["one_recording_count_gates"]["technically_eligible"] = False
        def duplicate_raw(corpus, report, _attempts, _files):
            raw = self.sources[0][1]["raw_sha256"]
            corpus["recordings"][0]["raw_sha256"] = raw
            report["recordings"][0]["raw_sha256"] = raw
        for mutation, code in ((lambda c, r, a, f: r["recordings"].pop(), "screen_corpus_roster_mismatch"),
                               (wrong_status, "unavailable_screen_status"),
                               (changed_gates, "screen_count_decision_replay"),
                               (duplicate_raw, "screen_duplicate_raw"),
                               (lambda c, r, a, f: f.update({"extra.json": b"{}"}), "screen_counts_only_members"),
                               (lambda c, r, a, f: a[0][1]["artifact_sha256"].update({"run.log": "0"*64}),
                                "screen_predecessor_pins")):
            with self.subTest(code=code):
                self.request["evidence_sha256"]["screen"] = self.screen_bundle(mutate=mutation)
                with self.assertRaisesRegex(ValueError, code):
                    self.execute("lock")
        self.request["evidence_sha256"]["screen"] = "0"*64
        with self.assertRaisesRegex(ValueError, "screen_bundle_digest"):
            self.execute("inspect")
        self.assertFalse(self.output.exists())

    def test_full_candidate_set_and_declared_sessions_are_required(self):
        sessions = self.request["session_declaration"]["outings"]
        removed = sessions.pop()
        with self.assertRaisesRegex(ValueError, "whole_screen_separate_held_sessions"):
            self.execute("lock")
        primary = sessions[0]
        sessions.append({**removed, "session_id_private": primary["session_id_private"]})
        with self.assertRaisesRegex(ValueError, "distinct_session_declaration_required"):
            self.execute("lock")
        sessions[-1] = removed
        self.request["owner_statement"]["recorded_on"] = "2019-12-31"
        with self.assertRaisesRegex(ValueError, "confirmation_predates_screen"):
            self.execute("lock")
        self.request["owner_statement"]["recorded_on"] = "2999-01-01"
        with self.assertRaisesRegex(ValueError, "confirmation_future"):
            self.execute("lock")

    def test_legacy_and_other_used_recordings_cannot_be_admitted(self):
        self.request["legacy_development"] = None
        self.assertTrue(self.execute("inspect")["legacy_recording_evidence_required"])
        with self.assertRaisesRegex(ValueError, "metadata_evidence_pending"):
            self.execute("lock")
        raw = self.sources[0][1]["raw_sha256"]
        self.request["legacy_development"] = self.legacy_inventory(overlapping_raw=raw)
        with self.assertRaisesRegex(ValueError, "prior_recording_overlap"):
            self.execute("lock")
        self.request["legacy_development"] = self.legacy_inventory()
        self.request["other_previously_used_recordings"] = [{"raw_sha256": raw, "label_private": "previous study recording",
            "source_interval_ns": None, "log_interval_ns": None, "evidence_reference_private": "Previous synthetic run."}]
        with self.assertRaisesRegex(ValueError, "prior_recording_overlap"):
            self.execute("lock")

    def test_expanded_legacy_scope_refuses_the_early_map_and_incomplete_inventory(self):
        self.request["legacy_development"] = self.legacy_inventory(recording_count=10)
        with self.assertRaisesRegex(ValueError, "legacy_session_map_count expected=67 found=10"):
            self.execute("inspect")
        self.request["legacy_development"] = self.legacy_inventory()
        path = self.project / "outputs/diagnostics/data/expanded_corpus_inventory_v0121/mcap_inventory.csv"
        complete = path.read_bytes()
        incomplete = b"\n".join(complete.splitlines()[:-1]) + b"\n"
        path.write_bytes(incomplete)
        self.request["legacy_development"]["inventory"] = registry.sha(incomplete)
        with self.assertRaisesRegex(ValueError, "legacy_inventory_count expected=67 found=66"):
            self.execute("lock")
        mismatched = complete.replace(b"legacy_66.mcap", b"unmapped_66.mcap")
        path.write_bytes(mismatched)
        self.request["legacy_development"]["inventory"] = registry.sha(mismatched)
        with self.assertRaisesRegex(ValueError, "legacy_inventory_scope"):
            self.execute("lock")
        self.assertFalse(self.output.exists())

    def test_exact_pair_resolution_is_required_for_prior_clock_overlap(self):
        _, identity, metadata = self.sources[0]
        raw = identity["raw_sha256"]
        data = screen._clocks(json.loads(metadata[screen.LINEAGE["inventory.json"]]),
                              json.loads(metadata[screen.LINEAGE["readiness.json"]]), raw,
                              registry.sha(metadata[screen.LINEAGE["registration/registration.json"]]))
        prior = {"source_interval_ns": data["source_interval_ns"], "log_interval_ns": [0, SECOND]}
        self.historical_evidence(changed_clock=(7, prior))
        pending, = self.execute("inspect")["unresolved_session_pairs_private"]
        self.assertEqual(pending["roles"], ["observed_consumed", "successor_candidate"] if pending["raw_sha256"][1] == raw
                         else ["successor_candidate", "observed_consumed"])
        self.assertEqual(pending["status"], "clock_overlap_or_touch")
        with self.assertRaisesRegex(ValueError, "metadata_evidence_pending"):
            self.execute("lock")
        self.request["session_pair_resolutions"] = [{"raw_sha256": pending["raw_sha256"],
            "reason_private": "Independent synthetic recorder session records checked for this pair."}]
        self.assertEqual(self.execute("inspect")["status"], "a2_successor_holdout_metadata_ready")

    def test_exact_match_on_both_clocks_cannot_be_waived_by_a_pair_statement(self):
        first, second = "a"*64, "b"*64
        clocks = {"source_interval_ns": [10, 11], "log_interval_ns": [20, 21]}
        candidates = {first: {**clocks, "folder": "first", "role": "successor_candidate"}}
        references = {second: {**clocks, "folder": "second", "role": "development"}}
        _, pending = api._session_pairs(candidates, references,
                                       [{"raw_sha256": [first, second], "reason_private": "Synthetic separation statement."}])
        self.assertEqual(pending[0]["status"], "same_intervals_on_both_clocks")

    def test_missing_clock_comparison_remains_explicit(self):
        self.historical_evidence(changed_clock=(0, {"source_interval_ns": None, "log_interval_ns": None}))
        result = self.execute("inspect")["unresolved_session_pairs_private"]
        self.assertEqual([row["status"] for row in result], ["no_comparable_clock"] * 2)

    def test_exposure_requires_config_and_refuses_renamed_authorizations_and_exports(self):
        shutil.rmtree(self.configuration)
        with self.assertRaisesRegex(ValueError, "exposure_real_directory_required"):
            self.execute("lock")
        self.request["legacy_development"] = self.legacy_inventory()
        (self.configuration / "linked").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "exposure_symlink_directory"):
            self.execute("lock")
        (self.configuration / "linked").unlink()
        auth = self.configuration / "approved"
        write(auth, self.sources[0][0].auth)
        with self.assertRaisesRegex(ValueError, "pending_development_authorization"):
            self.execute("lock")
        auth.unlink()
        write(self.project / "outputs/unimported/numeric_export.json", {"contract_revision": numeric.REVISION,
              "purpose": numeric.PURPOSE, "status": "complete", "recordings": [self.sources[1][1]]})
        with self.assertRaisesRegex(ValueError, "existing_development_export"):
            self.execute("lock")

    def test_registry_ancestry_and_consumed_mapping_are_replayed(self):
        for mutation, code in ((lambda value: value.update(parent_registry_sha256="0"*64), "original_registry_parent_chain"),
                               (lambda value: value["events"].pop(0), "original_registry_event_prefix"),
                               (lambda value: value.update(objects_sha256=[]), "original_registry_objects")):
            self.historical_evidence(mutation=mutation)
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                self.execute("lock")
        self.historical_evidence()
        self.manifest["outings"][0]["raw_sha256_by_recording"]["old"] = "0"*64
        self.pin_consumed()
        with self.assertRaisesRegex(ValueError, "consumed_holdout_raw_mapping"):
            self.execute("lock")
        self.manifest["outings"][0]["raw_sha256_by_recording"]["old"] = self.historic[-2]["raw_sha256"][0]
        self.claim["exposure_registry"]["checked_registry_sha256"] = "0"*64
        self.pin_consumed()
        with self.assertRaisesRegex(ValueError, "consumed_holdout_evidence"):
            self.execute("lock")

    def test_atomic_retry_uses_the_same_ledger_and_exact_files(self):
        with patch.object(api.os, "rename", side_effect=OSError("interrupted publication")):
            with self.assertRaisesRegex(OSError, "interrupted publication"):
                self.execute("lock")
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.output.parent.iterdir()), [self.output.with_suffix(".sha256")])
        original = self.request["owner_statement"]["basis_private"]
        self.request["owner_statement"]["basis_private"] = "Changed declaration."
        with self.assertRaisesRegex(ValueError, "cannot_replace_original_lock"):
            self.execute("lock")
        self.request["owner_statement"]["basis_private"] = original
        result = self.execute("lock")
        extra = self.output / "extra.json"
        write(extra, {})
        with self.assertRaisesRegex(ValueError, "exact_lock_file_set"):
            self.execute("verify", result["lock_sha256"])
        extra.unlink()
        (self.output / api.PLAN).chmod(0o644)
        with self.assertRaisesRegex(ValueError, "lock_private_regular_file"):
            self.execute("verify", result["lock_sha256"])

    def test_new_exposure_is_rechecked_before_publication(self):
        original_write = api._write
        def write_with_new_authorization(path, raw):
            original_write(path, raw)
            if path.name == api.PLAN:
                write(self.configuration / "new_authorization.json", self.sources[0][0].auth)

        with patch.object(api, "_write", side_effect=write_with_new_authorization):
            with self.assertRaisesRegex(ValueError, "pending_development_authorization"):
                self.execute("lock")
        self.assertFalse(self.output.exists())
        self.assertFalse(self.output.with_suffix(".sha256").exists())
