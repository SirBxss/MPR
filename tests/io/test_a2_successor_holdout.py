"""Synthetic count-to-lock checks with the original split and exposure kept intact."""

from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from lane_residuals.domain import a2_matched_budget as budget, generic_cohort as cohort
from lane_residuals.domain.independent_outing_intake import OutingEligibilityEvidence, evaluate_outing_eligibility
from lane_residuals.io import a2_matched_budget as held, a2_successor_holdout as api, artifact_registry as registry
from lane_residuals.io import development_experiment as experiment
from tests.workflows import test_numeric_export as native


def write(path: Path, value: dict) -> str:
    raw = experiment.encoded(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return registry.sha(raw)


class SuccessorHoldoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = native.NumericExportTests()
        cls.addClassCleanup(cls.fixture.doCleanups)
        cls.fixture.setUp()
        cls.fixture.prepare(times=tuple(2_000_000_000 + j * 250_000_000 for j in range(501)))
        producer = cls.fixture.ready["runtime_source_sha256"]
        reviewed = patch.object(registry.policy, "REVIEWED_NUMERIC_PRODUCERS", (*registry.policy.REVIEWED_NUMERIC_PRODUCERS, producer))
        reviewed.start()
        cls.addClassCleanup(reviewed.stop)
        fixture = cls.fixture.fixture
        paths = (fixture.directory / "registration.json", fixture.directory / "source_specification.json",
                 fixture.args.preserved_inventory_report, fixture.args.preserved_decode_report,
                 cls.fixture.arguments.preserved_readiness_report)
        cls.metadata = dict(zip(api.LINEAGE.values(), (p.read_bytes() for p in paths)))
        cls.registration = json.loads(paths[0].read_bytes())["recordings"][0]
        fixture.raw.unlink()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "project"
        self.private = self.project / "data/catalog/private"
        self.private.mkdir(parents=True)
        subprocess.run(["git", "-C", str(self.project), "init", "-q"], check=True)
        (self.project / ".gitignore").write_text("data/\n")
        paths = api.EvidencePaths(*(self.root / name for name in ("experiment.json", "budget.json", "claim.json", "held.json", "screen.zip")))
        self.paths = paths
        self.request_path = self.root / "request.json"

        historic = [{"raw_sha256": [str(i + 1) * 64], "session_id_private": f"old-{i}",
                     "outing_id": f"outing_{i:03d}", "cohort_role": "development" if i < 7 else "final_test"}
                    for i in range(9)]
        records = [{"raw_sha256": row["raw_sha256"][0], "canonical_paths_private": [f"/offline/{row['outing_id']}.mcap"],
                    "source_locators": [], "session_link_conflict": False, "linked_development_exclusion": False,
                    "permanent_development_reservation": False, "complete_publication_observed": False} for row in historic]
        self.history = {"events": [], "objects_sha256": [], "records": records, "contract_revision": registry.policy.REVISION}
        history_pin = write(self.private / "old_registry/registry.json", self.history)
        self.original = self.private / "original"
        declaration_pin = write(self.original / "session_declaration.json", self.declaration(
            [{"raw_sha256": row["raw_sha256"], "session_id_private": row["session_id_private"], "separate_physical_session": True}
             for row in historic]))
        manifest_pin = write(self.original / "cohort_manifest.json", {})
        cohort_pin = write(self.original / "cohort.json", {"contract_revision": cohort.REVISION, "status": "complete",
            "roles_assigned": True, "cohort_lock_created": True, "registry_sha256": history_pin, "manifest_sha256": manifest_pin,
            "session_declaration_sha256": declaration_pin, "outings": historic})
        old_request = dict.fromkeys(experiment.REQUEST_FIELDS)
        old_request.update(contract_revision=experiment.REVISION, expected_cohort_sha256=cohort_pin,
            expected_original_registry_sha256=history_pin, expected_export_receipt_sha256="1" * 64,
            archive_sha256=["2" * 64], descendants=[], cohort_directory=str(self.original),
            original_registry_directory=str(self.private / "old_registry"))
        experiment_dir = self.root / "accepted_experiment"
        self.paths = paths = api.EvidencePaths(experiment_dir / "experiment.json", paths.budget_plan, paths.consumed_claim,
                                              paths.consumed_manifest, paths.screen)
        request_pin = write(experiment_dir / "request.json", old_request)
        experiment_pin = write(paths.experiment, {"original_cohort_sha256": cohort_pin, "original_registry_sha256": history_pin,
            "latest_registry_sha256": history_pin, "request_sha256": request_pin})
        self.budget_plan = {"protocol": budget.PROTOCOL, "held_outcomes_opened": False,
            "identity": {"original_experiment_sha256": experiment_pin, "held_cohort_sha256": cohort_pin},
            "labelled_calibration_outings": [r["outing_id"] for r in historic[:5]],
            "development_query_outings": [r["outing_id"] for r in historic[:6]],
            "excluded_prior_outer_outing": historic[6]["outing_id"], "catalogue": [[0., 0.]], "contexts": [{}]}
        budget_pin = write(paths.budget_plan, self.budget_plan)
        old_manifest = {"revision": held.HELD_REVISION, "cohort_sha256": cohort_pin, "target": experiment.PROTOCOL["target"],
                        "attestations": dict.fromkeys(held.ATTESTATIONS, True), "registry_descendants": [],
                        "outings": [{"outing_id": row["outing_id"], "raw_sha256_by_recording": {"old": row["raw_sha256"][0]}}
                                    for row in historic[-2:]]}
        prior_pin = write(paths.consumed_manifest, old_manifest)
        claim_pin = write(paths.consumed_claim, {"protocol": {"revision": "a2-held-intact-window-policy-comparison-v1"},
            "held_manifest_sha256": prior_pin, "held_cohort_sha256": cohort_pin, "exposure_registry": {"checked_registry_sha256": history_pin}})
        self.request = {"revision": api.REVISION, "study": "matched_whole_outing_budgets", "owner_statement": {
            "recorded_on": "2026-01-02", "basis_private": "Synthetic owner confirmation.", "distinct_from_one_another": True,
            "distinct_from_previously_used_drives": True},
            "evidence_sha256": {"experiment": experiment_pin, "budget_plan": budget_pin, "consumed_manifest": prior_pin,
                                "consumed_claim": claim_pin, "screen": self.screen_bundle()},
            "session_declaration": self.declaration([{"raw_sha256": [self.registration["raw_sha256"]],
                "session_id_private": "new-physical-session", "separate_physical_session": True}])}
        self.output = self.project / api.LOCATION / cohort_pin
        source = {"consumer_git_tree": "a" * 40, "consumer_runtime_source_sha256": "b" * 64, "consumer_git_commit": "c" * 40}
        mocked = patch.object(api, "source_guard", return_value=source)
        mocked.start()
        self.addCleanup(mocked.stop)

    @staticmethod
    def declaration(outings):
        return {"contract_revision": cohort.DECLARATION_REVISION, "purpose": "owner_declared_physical_session_membership",
                "evidence_status": cohort.EVIDENCE_STATUS, "declaration_text_private": "Synthetic outings.",
                "independence_basis_private": "Synthetic owner basis.", "outings": outings}

    def screen_bundle(self, *, change_decision=False, unexpected=False) -> str:
        prefix = "attempts/synthetic/attempt_0001/"
        attempt = {"status": "screen_complete", "folder": "synthetic", "raw_sha256": self.registration["raw_sha256"],
                   "path_private": self.registration["canonical_path_private"],
                   "artifact_sha256": {path: registry.sha(raw) for path, raw in self.metadata.items()},
                   "one_recording_count_gates": asdict(evaluate_outing_eligibility(
                       OutingEligibilityEvidence(1, 125_000_000_000, True, 501, 0, 501, 501, 501)))}
        if change_decision:
            attempt["one_recording_count_gates"]["technically_eligible"] = False
        corpus = experiment.encoded({})
        report = {"format": "mpr_existing_recording_screen_result_v1", "plan_only": False, "stop_reason": None,
            "physical_outings_admitted": False, "corpus_sha256": registry.sha(corpus), "statuses": {"screen_complete": 1},
            "recordings": [{"folder": "synthetic", "screen_status": "screen_complete", "attempt": attempt,
                            "size_bytes": self.registration["size_bytes"], "latest_preserved_attempt": prefix + "attempt.private.json"}]}
        files = {prefix + name: raw for name, raw in self.metadata.items()}
        files.update({prefix + "attempt.private.json": experiment.encoded(attempt),
                      "screening_result.private.json": experiment.encoded(report), "corpus.private.json": corpus})
        if unexpected:
            files["payload.npz"] = b"must not decode"
        with ZipFile(self.paths.screen, "w") as archive:
            for name, raw in files.items():
                archive.writestr(name, raw)
            archive.writestr("SHA256SUMS", "".join(f"{registry.sha(raw)}  {name}\n" for name, raw in files.items()))
        return registry.sha(self.paths.screen.read_bytes())

    def execute(self, action):
        return api.run(action, project=self.project, source=self.project, paths=self.paths, owner_request=self.request_path,
                       request_sha256=write(self.request_path, self.request), expected_tree="a" * 40, expected_runtime="b" * 64)

    def test_native_count_replay_and_atomic_read_only_lock_replay(self):
        previous = (self.original / "cohort.json").read_bytes()
        self.assertEqual(self.execute("inspect")["status"], "a2_successor_holdout_metadata_ready")
        self.assertFalse(self.output.exists())
        report = self.execute("lock")
        self.assertEqual((report["observed_outings"], report["complete_condition_frames"], report["calibration_subsets"]), (1, 501, 16))
        self.assertEqual(report, self.execute("verify"))
        self.assertEqual(report, self.execute("lock"))
        plan = json.loads((self.output / api.PLAN).read_bytes())
        lock = json.loads((self.output / api.LOCK).read_bytes())
        self.assertEqual(plan["outings"][0]["cohort_role"], "final_test")
        self.assertEqual(len(plan["consumed_holdouts"]["outings"]), 2)
        self.assertFalse(lock["observed_read_authorized"])
        self.assertEqual((self.original / "cohort.json").read_bytes(), previous)
        write(self.output / api.LOCK, {**lock, "observed_read_authorized": True})
        with self.assertRaisesRegex(ValueError, "experiment_input_digest_mismatch"):
            self.execute("verify")

    def test_owner_statement_scope_and_count_decision_cannot_admit_an_edited_roster(self):
        self.request["owner_statement"]["distinct_from_previously_used_drives"] = False
        with self.assertRaisesRegex(ValueError, "owner_separation_confirmation"):
            self.execute("lock")
        self.request["owner_statement"]["distinct_from_previously_used_drives"] = True
        self.request["evidence_sha256"]["screen"] = self.screen_bundle(change_decision=True)
        with self.assertRaisesRegex(ValueError, "screen_count_decision_replay"):
            self.execute("lock")
        self.assertFalse(self.output.exists())

    def test_scope_and_screen_are_counts_only(self):
        self.request["session_declaration"]["outings"] = []
        with self.assertRaisesRegex(ValueError, "cohort_outing_limit"):
            self.execute("inspect")
        self.request["evidence_sha256"]["screen"] = self.screen_bundle(unexpected=True)
        with self.assertRaisesRegex(ValueError, "screen_counts_only_members"):
            self.execute("lock")
        self.assertFalse(self.output.exists())

    def test_candidate_raw_and_possible_links_to_history_fail(self):
        candidates, registrations, _ = api._screen(self.paths.screen, self.request["evidence_sha256"]["screen"], registry.ObjectStore())
        raw = self.registration["raw_sha256"]
        old = self.history["records"][0]["raw_sha256"]
        for field in ("raw_sha256", "canonical_paths_private"):
            poisoned = deepcopy(self.history)
            poisoned["records"][0][field] = raw if field == "raw_sha256" else [self.registration["canonical_path_private"]]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "history_raw_or_path_overlap"):
                api._holdouts(self.request["session_declaration"], candidates, registrations, poisoned, {old: "old-drive"})
        possible = {**self.history, "events": [{"kind": "relationship", "claim": {
            "left": f"raw:{raw}", "right": f"raw:{old}", "status": "unresolved"}}]}
        with self.assertRaisesRegex(ValueError, "possible_session_or_exposure_link"):
            api._holdouts(self.request["session_declaration"], candidates, registrations, possible, {old: "old-drive"})

    def test_pending_development_authorization_and_omitted_history_block_lock(self):
        new = self.project / "config/private/approval.json"
        write(new, self.fixture.auth)
        with self.assertRaisesRegex(ValueError, "pending_development_authorization"):
            self.execute("lock")
        new.unlink()
        write(self.private / "later/registry.json", {"events": [{"kind": "new_evidence"}]})
        with self.assertRaisesRegex(ValueError, "omits_current_registry_history"):
            self.execute("lock")
        self.assertFalse(self.output.exists())
