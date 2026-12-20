"""Synthetic MCAP and handoff regressions for the blind producer."""

from contextlib import nullcontext
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import numeric_export as numeric
from lane_residuals.domain import generic_cohort as cohort
from lane_residuals.io import a2_budget_pilot as reader, a2_matched_budget as held
from lane_residuals.io import artifact_registry as registry
from lane_residuals.io import development_experiment as experiment
from lane_residuals.io.recording_ingestion import file_state
from lane_residuals.workflows import a2_blind_handoff as blind
from lane_residuals.workflows import a2_matched_budget as evaluation
from tests.io.bounded_readiness_fixture import T
from tests.io import test_generic_cohort as cohort_fixtures
from tests.workflows import test_numeric_export as development

FIRST_OUTING = "outing_101"
SECOND_OUTING = "outing_102"


def _custody_document(plan_pin):
    return {"revision": blind.CUSTODY_REVISION, "approved_plan_sha256": plan_pin,
            "attestations": dict.fromkeys(held.ATTESTATIONS, True),
            "custodian": {"name": "Synthetic reviewer", "role": "Fixture custodian"},
            "reviewed_at_utc": "2026-01-02T03:04:05Z",
            "evidence_references": ["synthetic-custody-evidence"],
            "custodian_is_also_developer": True}


def _approved_export(path, plan_pin):
    blind.write(path, _custody_document(plan_pin))
    return dict(action="export", approved_plan_sha256=plan_pin,
                custody_attestation=path, custody_attestation_sha256=experiment.sha(path))


def _run_arguments(directory, output, cohort_pin="4" * 64):
    return dict(project=directory / "project", source=directory / "source", selection=directory / "select",
                experiment_directory=directory / "experiment", output=output, experiment_pin="1" * 64,
                expected_tree="2" * 40, expected_runtime="3" * 64, registry_directories=[],
                choice_sha256="5" * 64, cohort_sha256=cohort_pin)


class BlindArchiveTests(unittest.TestCase):
    def setUp(self):
        self.fixture = development.NumericExportTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.fixture.prepare(times=(T, T + 100_000_000, T + 200_000_000))
        registration = json.loads((self.fixture.fixture.directory / "registration.json").read_bytes())
        self.recording = blind.Recording(FIRST_OUTING, registration["recordings"][0], {},
                                         self.fixture.fixture.inventory["recordings"][0]["inventory"],
                                         self.fixture.fixture.decode["recordings"][0]["decode_check"],
                                         self.fixture.ready["recordings"][0])

    def capture(self):
        return blind._capture(self.recording, self.root, file_state(self.recording.path))

    def test_blind_archive_matches_existing_numeric_extractor_and_evaluator(self):
        self.fixture.export()
        self.assertEqual(self.fixture.status, 0)
        entry = blind._archive(self.recording, self.capture(), self.root, {})
        rows = json.loads((self.root / entry["row_manifest_path"]).read_bytes())
        path = self.root / entry["numeric_path"]
        spec = reader.Outing(entry["outing_id"], entry["producer_receipt_sha256"], path, entry["numeric_sha256"],
                             entry["geometry_profile_count"], rows)
        opened, _ = reader.open_accepted_outing(spec, labels=True)
        with np.load(self.fixture.arguments.output_directory / numeric.ARCHIVE, allow_pickle=False) as archive:
            for name in archive.files:
                if name in opened.archive.arrays:
                    np.testing.assert_array_equal(opened.archive.arrays[name], archive[name], err_msg=name)
        self.assertEqual(rows["conditioned_sequence_offsets"], [0, 3])
        receipt = self.root / spec.outing_id / "producer_receipt.private.json"
        self.assertEqual(json.loads(receipt.read_bytes())["eligible_sequences"], 1)

    def test_raw_digest_refused_before_any_decode(self):
        wrong = replace(self.recording, identity={**self.recording.identity, "raw_sha256": "0" * 64})
        with patch.object(blind.decoder, "check_decoding") as decoder:
            with self.assertRaisesRegex(ValueError, "blind_export_raw_hash_or_identity_mismatch"):
                blind._capture(wrong, self.root, file_state(wrong.path))
            decoder.assert_not_called()

    def test_preserved_readiness_integrity_refused_before_candidates(self):
        readiness = deepcopy(self.recording.readiness)
        readiness["stream_integrity"]["selected_payload_bytes_processed"] += 1
        wrong = replace(self.recording, readiness=readiness)
        with patch.object(blind, "collect_candidates") as collect:
            with self.assertRaisesRegex(ValueError, "blind_export_preserved_readiness_mismatch"):
                blind._capture(wrong, self.root, file_state(wrong.path))
            collect.assert_not_called()

    def test_unsupported_archive_leaves_no_producer_receipt(self):
        with self.assertRaisesRegex(ValueError, "matched_budget_held_row_support"):
            blind._archive(self.recording, self.capture()[:2], self.root, {})
        self.assertFalse((self.root / self.recording.outing_id / "producer_receipt.private.json").exists())

    def test_approved_plan_precedes_capture_and_manifest_requires_both_outings(self):
        created = self.root / "private-export"
        raw_states = {self.recording.path: file_state(self.recording.path)}
        planned = {"checked_registry_sha256": "7" * 64, "registry_descendants": []}
        with TemporaryDirectory() as isolated:
            args = _run_arguments(Path(isolated), created)
            with (patch.object(blind, "source_guard", return_value={"fixture": 1}),
                  patch.object(blind, "project_lock", return_value=nullcontext()),
                  patch.object(blind, "_prepare", return_value=(planned, [self.recording,
                               replace(self.recording, outing_id=SECOND_OUTING)], {}, raw_states)),
                  patch.object(blind, "_capture", wraps=blind._capture) as capture):
                plan_pin = blind.run(action="plan", **args)
                capture.assert_not_called()
                approval = _approved_export(self.root / "custody.private.json", plan_pin)
                with self.assertRaisesRegex(ValueError, "experiment_input_digest_mismatch"):
                    blind.run(**{**approval, "approved_plan_sha256": "0" * 64}, **args)
                capture.assert_not_called()
                self.assertFalse((created / blind.CLAIM).exists())
                original_archive = blind._archive

                def stop_second(recording, *arguments):
                    self.assertTrue((created / blind.CLAIM).is_file())
                    if recording.outing_id == SECOND_OUTING:
                        raise ValueError("fixture_second_outing_failure")
                    return original_archive(recording, *arguments)

                with patch.object(blind, "_archive", side_effect=stop_second):
                    with self.assertRaisesRegex(ValueError, "fixture_second_outing_failure"):
                        blind.run(**approval, **args)
                self.assertEqual(capture.call_count, 2)
            self.assertTrue((created / blind.CLAIM).is_file())
            self.assertTrue((created / "blind_export_failure.private.json").is_file())
            self.assertFalse((created / blind.MANIFEST).exists())
            self.assertTrue((created / ".capture" / FIRST_OUTING / numeric.ARCHIVE).is_file())

    def test_missing_false_and_wrong_plan_custody_refused_before_claim_and_capture(self):
        created = self.root / "private-export"
        with TemporaryDirectory() as isolated:
            args = _run_arguments(Path(isolated), created)
            with (patch.object(blind, "source_guard", return_value={"fixture": 1}),
                  patch.object(blind, "project_lock", return_value=nullcontext()),
                  patch.object(blind, "_prepare", return_value=({}, [self.recording], {}, {})),
                  patch.object(blind, "_capture") as capture):
                plan_pin = blind.run(action="plan", **args)
                with self.assertRaisesRegex(ValueError, "blind_export_recorded_custody_required"):
                    blind.run(action="export", approved_plan_sha256=plan_pin, **args)
                missing = self.root / "absent-custody.json"
                with self.assertRaises(FileNotFoundError):
                    blind.run(action="export", approved_plan_sha256=plan_pin, custody_attestation=missing,
                              custody_attestation_sha256="0" * 64, **args)
                cases = (
                    ("false", {**_custody_document(plan_pin), "attestations": dict.fromkeys(held.ATTESTATIONS, False)},
                     "blind_export_custody_facts_unconfirmed"),
                    ("wrong-plan", _custody_document("0" * 64), "blind_export_custody_plan_mismatch"),
                    ("missing-name", {**_custody_document(plan_pin), "custodian": {"name": "", "role": "reviewer"}},
                     "blind_export_custodian_identity"),
                )
                for title, document, error in cases:
                    with self.subTest(case=title):
                        path = self.root / (title + ".json")
                        blind.write(path, document)
                        with self.assertRaisesRegex(ValueError, error):
                            blind.run(action="export", approved_plan_sha256=plan_pin, custody_attestation=path,
                                      custody_attestation_sha256=experiment.sha(path), **args)
                self.assertFalse((created / blind.CLAIM).exists())
                capture.assert_not_called()

    def test_completed_two_outing_manifest_passes_the_existing_v2_reader(self):
        created = self.root / "private-export"
        mock_context = {"checked_registry_sha256": "7" * 64, "registry_descendants": []}
        second = replace(self.recording, outing_id=SECOND_OUTING,
                         identity={**self.recording.identity, "recording_id": "synthetic_other", "raw_sha256": "5" * 64})
        first_rows = self.capture()
        second_rows = [{**row, "recording_id": "synthetic_other"} for row in first_rows]
        roster = [self.recording, second]
        lock = self.root / "locked-fixture.json"
        blind.write(lock, {"contract_revision": cohort.REVISION, "status": "complete", "roles_assigned": True,
                           "cohort_lock_created": True, "required_final_count": 2,
                           "outings": [{"outing_id": record.outing_id, "cohort_role": "final_test",
                                        "session_id_private": record.outing_id, "raw_sha256": [record.identity["raw_sha256"]],
                                        "possible_component_sha256": [record.identity["raw_sha256"]],
                                        "technically_eligible": True, "linked_development_exclusion": False} for record in roster]})
        lock_pin = experiment.sha(lock)
        with TemporaryDirectory() as isolated:
            args = _run_arguments(Path(isolated), created, cohort_pin=lock_pin)
            with (patch.object(blind, "source_guard", return_value={"fixture": 1}),
                  patch.object(blind, "project_lock", return_value=nullcontext()),
                  patch.object(blind, "_prepare", return_value=(mock_context, roster, {}, {self.recording.path: file_state(self.recording.path)})),
                  patch.object(blind, "_capture", side_effect=[first_rows, second_rows]) as capture):
                plan_pin = blind.run(action="plan", **args)
                approval = _approved_export(self.root / "custody.private.json", plan_pin)
                manifest_pin = blind.run(**approval, **args)
                with self.assertRaisesRegex(ValueError, "blind_export_attempt_already_claimed"):
                    blind.run(**approval, **args)
                self.assertEqual(capture.call_count, 2)
        evidence = held.DevelopmentEvidence(None, {}, {"held_cohort_sha256": lock_pin}, lock,
                                            "7" * 64, {"records": [], "events": []})
        spec, _ = held.held_archives(lock, created / blind.MANIFEST, manifest_pin, evidence, self.root / "evaluation", {})
        self.assertEqual([row.spec.outing_id for row in spec], [FIRST_OUTING, SECOND_OUTING])
        record = created / blind.CUSTODY_RECORD
        self.assertEqual(record.read_bytes(), approval["custody_attestation"].read_bytes())
        manifest_path = created / blind.MANIFEST
        self.assertEqual(json.loads(manifest_path.read_bytes())["attestations"], _custody_document(plan_pin)["attestations"])
        claim = json.loads((created / blind.CLAIM).read_bytes())
        self.assertEqual(claim["custody_attestation_sha256"], experiment.sha(record))
        self.assertEqual(stat.S_IMODE(manifest_path.stat().st_mode), 0o600)
        for item in spec:
            block, _ = reader.open_accepted_outing(item.spec, labels=True)
            self.assertEqual(block.y.shape, (3, 21))
            self.assertEqual(stat.S_IMODE(item.spec.archive.stat().st_mode), 0o600)
            receipt = json.loads((item.spec.archive.parent / "producer_receipt.private.json").read_bytes())
            self.assertEqual(receipt["custody_attestation_sha256"], experiment.sha(record))


class BlindPlanTests(unittest.TestCase):
    def test_native_registry_replay_and_new_local_history_before_capture(self):
        fixture = cohort_fixtures.GenericCohortIOTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        lock, lock_pin = fixture.prepare_seven_outing_lock()
        project = fixture.native.project
        root = fixture.root
        original_directory, original_registry_pin = fixture.registry_directory, fixture.registry_pin
        experiment_dir, selection = root / "experiment-fixture", root / "selection-fixture"
        experiment_dir.mkdir()
        selection.mkdir()
        request = dict.fromkeys(experiment.REQUEST_FIELDS, "")
        request.update(contract_revision=experiment.REVISION, cohort_directory=str(fixture.output),
                       expected_cohort_sha256=lock_pin, original_registry_directory=str(original_directory),
                       expected_original_registry_sha256=original_registry_pin, expected_export_receipt_sha256="3" * 64,
                       descendants=[], archive_sha256=["4" * 64])
        blind.write(experiment_dir / "request.json", request)
        blind.write(experiment_dir / "experiment.json", {"request_sha256": experiment.sha(experiment_dir / "request.json"),
                                                        "latest_registry_sha256": original_registry_pin})
        experiment_pin = experiment.sha(experiment_dir / "experiment.json")
        versions = {"python": "fixture"}
        identity = {"held_cohort_sha256": lock_pin, "original_experiment_sha256": experiment_pin,
                    "source": {"consumer_git_tree": blind.CHOICES_TREE, "consumer_runtime_versions": versions}}
        ids = sorted(row["outing_id"] for row in lock["outings"] if row["cohort_role"] == "final_test")
        blind.write(selection / evaluation.PLAN, {"identity": identity, "held_roster": evaluation._roster_summary(ids),
                                                  "protocol": blind.policy.PROTOCOL, "held_outcomes_opened": False})
        blind.write(selection / evaluation.CHOICES, {"identity": identity, "protocol": blind.policy.PROTOCOL,
                                                     "held_outcomes_opened": False, "status": evaluation.FROZEN,
                                                     "native_choice_parity": {"passed": True},
                                                     "plan_sha256": experiment.sha(selection / evaluation.PLAN)})
        args = _run_arguments(root, root / "plan-fixture", cohort_pin=lock_pin)
        args.update(project=project, selection=selection, experiment_directory=experiment_dir,
                    experiment_pin=experiment_pin, choice_sha256=experiment.sha(selection / evaluation.CHOICES))

        context = blind.locked.load_context(cohort_directory=fixture.output, expected_cohort_sha256=lock_pin,
                                            original_registry_directory=original_directory)
        development_raw = next(row["raw_sha256"][0] for row in lock["outings"] if row["cohort_role"] == "development")
        files = blind.locked.readiness_files(context, development_raw)
        registration = registry.decode(context.original_objects[files["registration/registration.json"]])
        consent = deepcopy(fixture.native.fixture.auth)
        consent.update(authorized_raw_sha256=[development_raw], batch_id=registration["batch_id"],
                       registration_sha256=files["registration/registration.json"],
                       source_specification_sha256=files["registration/source_specification.json"],
                       preserved_readiness_report_sha256=files["readiness.json"])
        path = root / "new-development-consent.json"
        blind.write(path, consent)
        fixture.native.manifest.update(registrations=[], archives=[], relationships=[],
                                      additional_authorizations=[{"path": str(path), "expected_sha256": experiment.sha(path)}])
        child = original_directory.with_name(original_directory.name + "-next")
        fixture.native.output = child
        _, child_pin = fixture.native.create()

        original_open = Path.open

        def guarded_open(path, *arguments, **kwargs):
            if path.suffix == ".mcap":
                raise AssertionError("Raw file opened during metadata plan")
            return original_open(path, *arguments, **kwargs)

        with (patch.object(blind, "source_guard", return_value={"consumer_runtime_versions": versions}),
              patch.object(Path, "open", guarded_open)):
            with self.assertRaisesRegex(ValueError, "locked_registry_omits_project_history"):
                blind.run(action="plan", **args)
            self.assertFalse(args["output"].exists())
            plan_pin = blind.run(action="plan", **{**args, "registry_directories": [child]})
        report, _ = experiment.pinned_json(args["output"] / blind.PLAN, plan_pin)
        self.assertEqual(report["checked_registry_sha256"], child_pin)
        self.assertEqual([row["outing_id"] for row in report["recordings"]], ids)
        self.assertFalse((args["output"] / blind.CLAIM).exists())


if __name__ == "__main__":
    unittest.main()
