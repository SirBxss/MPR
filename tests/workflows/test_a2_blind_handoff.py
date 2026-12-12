"""Synthetic MCAP and handoff regressions for the blind producer."""

from contextlib import nullcontext
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import numeric_export as numeric
from lane_residuals.domain import generic_cohort as cohort
from lane_residuals.io import a2_budget_pilot as reader, a2_matched_budget as held
from lane_residuals.io import development_experiment as experiment
from lane_residuals.io.recording_ingestion import file_state
from lane_residuals.workflows import a2_blind_handoff as blind
from tests.io.bounded_readiness_fixture import T
from tests.workflows import test_numeric_export as development


class BlindArchiveTests(unittest.TestCase):
    def setUp(self):
        self.fixture = development.NumericExportTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.fixture.prepare(times=(T, T + 100_000_000, T + 200_000_000))
        registration = json.loads((self.fixture.fixture.directory / "registration.json").read_bytes())
        self.recording = blind.Recording("outing_010", registration["recordings"][0], {},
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

    def test_unsupported_archive_leaves_no_producer_receipt(self):
        with self.assertRaisesRegex(ValueError, "matched_budget_held_row_support"):
            blind._archive(self.recording, self.capture()[:2], self.root, {})
        self.assertFalse((self.root / self.recording.outing_id / "producer_receipt.private.json").exists())

    def test_approved_plan_precedes_capture_and_manifest_requires_both_outings(self):
        created = self.root / "private-export"
        raw_states = {self.recording.path: file_state(self.recording.path)}
        planned = {"checked_registry_sha256": "7" * 64, "registry_descendants": []}
        with TemporaryDirectory() as isolated:
            directory = Path(isolated)
            source, project, selection, experiment_directory = [directory / name for name in ("source", "project", "select", "experiment")]
            args = dict(project=project, source=source, selection=selection, experiment_directory=experiment_directory,
                        output=created, experiment_pin="1" * 64, expected_tree="2" * 40, expected_runtime="3" * 64,
                        registry_directories=[])
            with (patch.object(blind, "source_guard", return_value={"fixture": 1}),
                  patch.object(blind, "project_lock", return_value=nullcontext()),
                  patch.object(blind, "_prepare", return_value=(planned, [self.recording,
                               replace(self.recording, outing_id="outing_018")], {}, raw_states)),
                  patch.object(blind, "_capture", wraps=blind._capture) as capture):
                plan_pin = blind.run(action="plan", **args)
                capture.assert_not_called()
                with self.assertRaisesRegex(ValueError, "experiment_input_digest_mismatch"):
                    blind.run(action="export", approved_plan_sha256="0" * 64, **args)
                capture.assert_not_called()
                self.assertFalse((created / blind.CLAIM).exists())
                original_archive = blind._archive

                def stop_second(recording, *arguments):
                    if recording.outing_id == "outing_018":
                        raise ValueError("fixture_second_outing_failure")
                    return original_archive(recording, *arguments)

                with patch.object(blind, "_archive", side_effect=stop_second):
                    with self.assertRaisesRegex(ValueError, "fixture_second_outing_failure"):
                        blind.run(action="export", approved_plan_sha256=plan_pin, **args)
                self.assertEqual(capture.call_count, 2)
            self.assertTrue((created / blind.CLAIM).is_file())
            self.assertTrue((created / "blind_export_failure.private.json").is_file())
            self.assertFalse((created / blind.MANIFEST).exists())

    def test_completed_two_outing_manifest_passes_the_existing_v2_reader(self):
        created = self.root / "private-export"
        mock_context = {"checked_registry_sha256": "7" * 64, "registry_descendants": []}
        second = replace(self.recording, outing_id="outing_018",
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
            directory = Path(isolated)
            args = dict(project=directory / "project", source=directory / "source", selection=directory / "select",
                        experiment_directory=directory / "experiment", output=created, experiment_pin="1" * 64,
                        expected_tree="2" * 40, expected_runtime="3" * 64, registry_directories=[])
            with (patch.object(blind, "COHORT_SHA256", lock_pin),
                  patch.object(blind, "source_guard", return_value={"fixture": 1}),
                  patch.object(blind, "project_lock", return_value=nullcontext()),
                  patch.object(blind, "_prepare", return_value=(mock_context, roster, {}, {self.recording.path: file_state(self.recording.path)})),
                  patch.object(blind, "_capture", side_effect=[first_rows, second_rows]) as capture):
                plan_pin = blind.run(action="plan", **args)
                manifest_pin = blind.run(action="export", approved_plan_sha256=plan_pin, **args)
                with self.assertRaisesRegex(ValueError, "blind_export_attempt_already_claimed"):
                    blind.run(action="export", approved_plan_sha256=plan_pin, **args)
                self.assertEqual(capture.call_count, 2)
        evidence = held.DevelopmentEvidence(None, {}, {"held_cohort_sha256": lock_pin}, lock,
                                            "7" * 64, {"records": [], "events": []})
        spec, _ = held.held_archives(lock, created / blind.MANIFEST, manifest_pin, evidence, self.root / "evaluation", {})
        self.assertEqual([row.spec.outing_id for row in spec], list(blind.OUTINGS))
        for item in spec:
            block, _ = reader.open_accepted_outing(item.spec, labels=True)
            self.assertEqual(block.y.shape, (3, 21))


if __name__ == "__main__":
    unittest.main()
