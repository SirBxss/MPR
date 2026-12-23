"""Verify the frozen two-policy scoring boundary with synthetic recordings."""

from importlib.metadata import version
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_joint_weights as joint, a2_matched_budget as policy, generic_cohort as cohort
from lane_residuals.domain.a2_joint_dynamics import native_config
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.domain.recording_ingestion import RecordingIngestionError
from lane_residuals.io import a2_budget_pilot as reader, a2_continuous_rate as rate_io
from lane_residuals.io import a2_matched_budget as evidence, development_experiment as original
from lane_residuals.workflows import a2_blind_handoff as blind, a2_budget_pilot as guarded, a2_continuous_rate as rate
from lane_residuals.workflows import a2_held_planner_comparison as compare, a2_joint_weights as stage2, a2_matched_budget as budget
from lane_residuals.workflows.locked_development_export import write
from tests.domain.test_a2_matched_budget import SOLVERS
from tests.workflows.test_a2_budget_pilot import PilotFixture


def read(path):
    return original.pinned_json(path, original.sha(path))[0]


@unittest.skipUnless(SOLVERS, "requires the accepted Stage 2 solver versions")
class HeldPlannerComparisonTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        project = root / "project"
        self.catalog = project / "data/catalog/private"
        self.catalog.mkdir(parents=True)
        fixture = PilotFixture(project)
        self.study, self.output = root / "study", root / "compare"
        self.study.mkdir(mode=0o700)
        self.claim = self.study / budget.EVALUATION_CLAIM
        self.args = fixture.arguments(self.study)
        self.held = self._held(root, fixture)
        self.index = fixture.checkpoint / "registry.json"
        self.index.write_bytes(original.encoded({**read(self.index), "records": []}))
        request = fixture.experiment / "request.json"
        request.write_bytes(original.encoded({**read(request), "cohort_directory": str(self.held.parent),
                                               "expected_cohort_sha256": original.sha(self.held.parent / "cohort.json"),
                                               "expected_original_registry_sha256": original.sha(self.index)}))
        marker = fixture.experiment / "experiment.json"
        marker.write_bytes(original.encoded({**read(marker), "request_sha256": original.sha(request),
                                              "latest_registry_sha256": original.sha(self.index)}))
        self.args["experiment_sha256"] = original.sha(marker)
        source = {"consumer_git_tree": self.args["expected_tree"], "consumer_runtime_source_sha256": self.args["expected_runtime"],
                  "consumer_runtime_versions": {"fixture": "pinned"}}
        accepted = SimpleNamespace(layout={"fold": read(marker)["folds"][0], "saved_model_sha256": {}, "training_contexts": []},
                                   flow_result_sha256="f" * 64, runtime_versions=source["consumer_runtime_versions"])
        for module, name, value in ((guarded, "source_guard", source), (rate_io, "accepted_grid", accepted)):
            patcher = patch.object(module, name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

        selection = root / "selection.zip"
        selection.touch()
        identity = rate._identity(self.args, source, original.sha(selection), accepted)
        identity["solver_versions"] = {name: version(name) for name in ("casadi", "scipy")}
        self.stage1_sha = "b" * 64
        pins = self._stage2(root, identity, selection)
        cohort_pin = original.sha(self.held.parent / "cohort.json")
        prior_source = {**source, "consumer_git_tree": compare.CHOICES_TREE,
                        "consumer_runtime_source_sha256": compare.BUDGET_RUNTIME}
        prior_identity = {key: value for key, value in identity.items() if key != "stage1_landscape_sha256"}
        prior_identity.update(source=prior_source, stage2_landscape_sha256=pins["stage2_sha256"],
                              stage2_evaluation_sha256=pins["stage2_evaluation_sha256"], held_cohort_sha256=cohort_pin)
        choice_sha = self._budget_seal(prior_identity, fixture.outings[1:6])
        self._capture_receipts(identity, choice_sha, cohort_pin)
        self.request = {"comparison_dir": self.output, "args": self.args, "pins": {**pins, "held_cohort_sha256": cohort_pin},
                        "choice_sha256": choice_sha, "held_manifest": self.held, "held_manifest_sha256": original.sha(self.held),
                        "stage1_sha256": self.stage1_sha}

    def _held(self, root, fixture):
        folder = root / "held"
        folder.mkdir()
        lock_rows, archives = [], []
        for number in (1, 2):
            oid, rid = f"synthetic_final_{number}", f"synthetic_recording_{number}"
            raw = f"{500 + number:064x}"
            lock_rows.append({"outing_id": oid, "session_id_private": oid, "raw_sha256": [raw], "cohort_role": "final_test",
                              "technically_eligible": True, "linked_development_exclusion": False, "possible_component_sha256": [raw]})
            with np.load(fixture.numeric_paths[fixture.outings[number]], allow_pickle=False) as archive:
                arrays = dict(archive)
            arrays["recording_id"] = np.full(len(arrays["recording_id"]), rid, dtype="<U48")
            directory = folder / oid
            directory.mkdir()
            numeric, rows = directory / "residuals.npz", directory / "conditioned_rows.private.json"
            np.savez_compressed(numeric, **arrays)
            write(rows, {"outing_id": oid, "archive_sha256": original.sha(numeric),
                         **{name: arrays[name].tolist() for name in (*reader.IDENTITIES, "conditioned_profile_indices",
                                                                     "conditioned_sequence_offsets")}})
            entry = {"outing_id": oid, "raw_sha256_by_recording": {rid: raw}, "numeric_path": f"{oid}/{numeric.name}",
                     "numeric_sha256": original.sha(numeric), "row_manifest_path": f"{oid}/{rows.name}",
                     "row_manifest_sha256": original.sha(rows), "geometry_profile_count": len(arrays["residuals_m"])}
            receipt = directory / "producer_receipt.private.json"
            write(receipt, {"outing_id": oid, "archive": entry, "raw_hash_verified": True,
                            "preserved_readiness_matched": True, "conditioned_profile_count": len(arrays["conditions"]),
                            "eligible_sequences": len(arrays["conditioned_sequence_offsets"]) - 1})
            archives.append({**entry, "producer_receipt_sha256": original.sha(receipt)})
        lock = folder / "cohort.json"
        write(lock, {"contract_revision": cohort.REVISION, "status": "complete", "roles_assigned": True,
                     "cohort_lock_created": True, "required_final_count": len(lock_rows), "outings": lock_rows})
        manifest = folder / "held_archives.private.json"
        write(manifest, {"revision": evidence.HELD_REVISION, "cohort_sha256": original.sha(lock),
                         "target": original.PROTOCOL["target"], "attestations": dict.fromkeys(evidence.ATTESTATIONS, True),
                         "registry_descendants": [], "outings": archives})
        return manifest

    def _capture_receipts(self, identity, choice_pin, cohort_pin):
        manifest = read(self.held)
        directory = self.held.parent
        source = {**identity["source"], "consumer_git_tree": compare.CAPTURE_TREE,
                  "consumer_runtime_source_sha256": compare.CAPTURE_RUNTIME}
        claim = {"revision": blind.REVISION, "source": source, "choice_sha256": choice_pin, "cohort_sha256": cohort_pin,
                 "checked_registry_sha256": original.sha(self.index)}
        recordings = []
        for entry in manifest["outings"]:
            (recording_id, raw), = entry["raw_sha256_by_recording"].items()
            recordings.append({"outing_id": entry["outing_id"], "recording_id": recording_id, "raw_sha256": raw,
                               "predecessor_sha256": "d" * 64})
        capture_plan = directory / blind.PLAN
        write(capture_plan, {**claim, "experiment_sha256": self.args["experiment_sha256"], "registry_descendants": [],
                             "recordings": recordings})
        custody = directory / blind.CUSTODY_RECORD
        write(custody, {"revision": blind.CUSTODY_REVISION, "approved_plan_sha256": original.sha(capture_plan),
                        "attestations": manifest["attestations"], "custodian": {"name": "Synthetic", "role": "Observer"},
                        "reviewed_at_utc": "2026-01-01T10:00:00Z", "evidence_references": ["synthetic evidence"],
                        "custodian_is_also_developer": False})
        claim.update(approved_plan_sha256=original.sha(capture_plan), custody_attestation_sha256=original.sha(custody))
        write(directory / blind.CLAIM, claim)
        for entry, recording in zip(manifest["outings"], recordings):
            receipt = directory / entry["outing_id"] / "producer_receipt.private.json"
            receipt.write_bytes(original.encoded({**read(receipt), **claim,
                                                   "predecessor_sha256": recording["predecessor_sha256"]}))
            entry["producer_receipt_sha256"] = original.sha(receipt)
        self.held.write_bytes(original.encoded(manifest))

    def _stage2(self, root, identity, selection):
        directory = root / "stage2"
        directory.mkdir()
        source = {**identity["source"], "consumer_git_tree": evidence.STAGE2_TREE,
                  "consumer_runtime_source_sha256": evidence.STAGE2_RUNTIME}
        previous = {**identity, "source": source, "stage1_landscape_sha256": self.stage1_sha}
        rate_z, joint_z = [0., 1.], [1., -1.]
        rate_policy, joint_policy = map(native_config, (rate_z, joint_z))
        rate_weights = [rate_policy.weight_curvature, rate_policy.weight_curvature_rate]
        joint_weights = [joint_policy.weight_curvature, joint_policy.weight_curvature_rate]
        write(directory / stage2.SLICE, {"passed": True, "exact_native_search_replay": True,
                                          "choices_log2": {compare.ARM: rate_z}})
        write(directory / stage2.NATIVE_PARITY, {"passed": True, "checks": [{"log2": joint_z, "feasible": True}]})
        landscape = directory / stage2.LANDSCAPE
        write(landscape, {"identity": previous, "status": stage2.FROZEN, "scope": joint.SCOPE, "protocol": joint.PROTOCOL,
                          "held_archive_opened": False, "independent_draws_generated": False,
                          "landscape": {"choices": {compare.ARM: {"stage1_log2": rate_z, "selected_log2": joint_z,
                                                                 "weights": joint_weights}}},
                          "stage1_slice_sha256": original.sha(directory / stage2.SLICE),
                          "selected_native_parity_sha256": original.sha(directory / stage2.NATIVE_PARITY)})
        evaluation = directory / stage2.EVALUATION
        write(evaluation, {"identity": previous, "status": stage2.COMPLETE, "scope": joint.SCOPE,
                           "held_archive_opened": False, "choice_sha256": original.sha(landscape),
                           "stage1_native_evaluation_exact_replay": True,
                           "comparisons": {compare.ARM: {"stage1_log2": rate_z, "stage1_weights": rate_weights,
                                                         "joint_log2": joint_z, "joint_weights": joint_weights}}})
        return {"selection_zip": selection, "selection_sha256": original.sha(selection), "stage2_directory": directory,
                "stage2_sha256": original.sha(landscape), "stage2_evaluation_sha256": original.sha(evaluation)}

    def _budget_seal(self, identity, labelled):
        plan = self.study / budget.PLAN
        write(plan, {"protocol": policy.PROTOCOL, "identity": identity, "held_outcomes_opened": False,
                     "held_roster": budget._roster_summary(["synthetic_final_1", "synthetic_final_2"]),
                     "catalogue": [[0., 0.], [1., 1.]]})
        trials = []
        for index, subset in enumerate(policy.memberships(labelled), start=1):
            winner = {"status": "selected", "candidate": 0, "prefix_candidate": 0, "prefix_agrees": True,
                      "coordinates": [0., 0.]}
            trials.append({"subset_index": index, "calibration_outings": list(subset), "budget": len(subset),
                           "choices": {arm: winner for arm in policy.ARMS}})
        checked = sorted([trial["subset_index"], arm, 0, 0] for trial in trials for arm in policy.ARMS)
        seal = self.study / budget.CHOICES
        write(seal, {"protocol": policy.PROTOCOL, "identity": identity, "status": budget.FROZEN, "held_outcomes_opened": False,
                     "plan_sha256": original.sha(plan), "trials": trials,
                     "native_choice_parity": {"passed": True, "choices_checked": len(checked), "checked_choices": checked,
                                              "additional_distinct_prefix_choices_checked": 0}})
        return original.sha(seal)

    def test_blind_plan_and_native_score_share_the_existing_single_use_gate(self):
        with patch.object(reader, "open_accepted_outing") as opened:
            plan = compare.plan(**self.request)
            self.assertEqual(compare.plan(**self.request), plan)
            opened.assert_not_called()
        self.assertEqual(plan["status"], compare.READY)
        self.assertFalse(self.claim.exists())
        native_reader = reader.open_accepted_outing

        def verify_claim(spec, *, labels):
            self.assertTrue(labels)
            self.assertEqual(read(self.claim)["protocol"], compare.PROTOCOL)
            return native_reader(spec, labels=labels)

        plan_pin = original.sha(self.output / compare.PLAN)
        with patch.object(reader, "open_accepted_outing", side_effect=verify_claim) as opened:
            result = compare.score(approved_plan_sha256=plan_pin, **self.request)
            self.assertEqual(opened.call_count, 2)
        self.assertEqual(result["status"], compare.COMPLETE)
        self.assertEqual(read(self.output / compare.RESULT), result)
        self.assertEqual(read(self.claim)["approved_plan_sha256"], plan_pin)
        self.assertEqual(read(self.claim)["custody_attestation_sha256"], plan["capture_claim"]["custody_attestation_sha256"])
        for oid, outing in result["outings"].items():
            saved = read(self.output / compare.OUTING_RECEIPT.format(oid))
            self.assertEqual(saved, {"outing_id": oid, "approved_plan_sha256": plan_pin, **outing})
            self.assertEqual(len(outing["selected_sequences"]), 12)
            for row in outing["policies"].values():
                self.assertEqual([s["sequence_index"] for s in row["sequence_scores"]],
                                 [s["sequence_index"] for s in outing["selected_sequences"]])
                self.assertIn("failures", row["nominal"])
        self.assertEqual(fmean(row["joint_minus_rate_percent"] for row in result["outings"].values()),
                         result["equal_outing_mean_joint_minus_rate_percent"])
        with patch.object(reader, "open_accepted_outing") as opened, self.assertRaises(FileExistsError):
            budget.evaluate(choice_sha256=self.request["choice_sha256"], held_manifest=self.held,
                            held_manifest_sha256=original.sha(self.held), held_cohort=None,
                            pins=self.request["pins"], **self.args)
        opened.assert_not_called()

    def test_stale_registry_and_wrong_plan_refuse_before_opening_outcomes(self):
        compare.plan(**self.request)
        with patch.object(reader, "open_accepted_outing") as opened:
            with self.assertRaisesRegex(RegistryError, "experiment_input_digest_mismatch"):
                compare.score(approved_plan_sha256="e" * 64, **self.request)
            path = self.catalog / "later"
            path.mkdir()
            snapshot = read(self.index)
            write(path / "registry.json", {**snapshot, "events": [*snapshot["events"], {"kind": "synthetic_later_event"}]})
            with self.assertRaisesRegex(RegistryError, "handoff_omits_current_registry_history"):
                compare.score(approved_plan_sha256=original.sha(self.output / compare.PLAN), **self.request)
            opened.assert_not_called()
        self.assertFalse(self.claim.exists())
        self.assertTrue((self.output / "observed_evaluation_failure_before_claim_001.private.json").is_file())

    def test_scoring_failure_retains_first_outing_and_the_shared_claim(self):
        compare.plan(**self.request)
        native_reader = reader.open_accepted_outing

        def fail_second(spec, *, labels):
            if spec.outing_id == "synthetic_final_2":
                raise ValueError("synthetic_read_failed")
            return native_reader(spec, labels=labels)

        plan_pin = original.sha(self.output / compare.PLAN)
        with patch.object(reader, "open_accepted_outing", side_effect=fail_second), self.assertRaisesRegex(ValueError, "synthetic_read_failed"):
            compare.score(approved_plan_sha256=plan_pin, **self.request)
        self.assertTrue(self.claim.is_file())
        self.assertFalse((self.output / compare.RESULT).exists())
        saved = read(self.output / budget.AFTER_CLAIM_FAILURE)
        self.assertEqual(list(saved["completed_outings"]), ["synthetic_final_1"])
        with patch.object(reader, "open_accepted_outing") as opened, self.assertRaisesRegex(RegistryError, "scoring_already_attempted"):
            compare.score(approved_plan_sha256=plan_pin, **self.request)
        opened.assert_not_called()

    def test_existing_budget_claim_blocks_the_new_scorer_before_any_outcome_read(self):
        compare.plan(**self.request)
        write(self.claim, {"protocol": policy.PROTOCOL, "choice_sha256": self.request["choice_sha256"]})
        with patch.object(reader, "open_accepted_outing") as opened, self.assertRaisesRegex(RegistryError, "shared_evaluation_already_claimed"):
            compare.score(approved_plan_sha256=original.sha(self.output / compare.PLAN), **self.request)
        opened.assert_not_called()
        self.assertEqual(read(self.claim)["protocol"], policy.PROTOCOL)

    def test_unbound_custody_and_legacy_receipts_refuse_before_a_claim(self):
        custody = self.held.parent / blind.CUSTODY_RECORD
        approved = custody.read_bytes()
        custody.write_bytes(original.encoded({**read(custody), "evidence_references": ["changed"]}))
        with patch.object(reader, "open_accepted_outing") as opened:
            with self.assertRaisesRegex(RegistryError, "experiment_input_digest_mismatch"):
                compare.plan(**self.request)
            custody.write_bytes(approved)
            manifest = read(self.held)
            entry = manifest["outings"][0]
            receipt = self.held.parent / entry["outing_id"] / "producer_receipt.private.json"
            original_receipt = read(receipt)
            for key, changed in (("revision", "a2-blind-archive-production-v1"),
                                 ("custody_attestation_sha256", "e" * 64), ("approved_plan_sha256", "e" * 64),
                                 ("choice_sha256", "e" * 64), ("cohort_sha256", "e" * 64),
                                 ("checked_registry_sha256", "e" * 64),
                                 ("source", {**original_receipt["source"], "consumer_git_tree": "e" * 40})):
                with self.subTest(key=key):
                    receipt.write_bytes(original.encoded({**original_receipt, key: changed}))
                    entry["producer_receipt_sha256"] = original.sha(receipt)
                    self.held.write_bytes(original.encoded(manifest))
                    with self.assertRaisesRegex(RecordingIngestionError, "producer_custody_binding"):
                        compare.plan(**{**self.request, "held_manifest_sha256": original.sha(self.held)})
            opened.assert_not_called()
        self.assertFalse(self.claim.exists())

    def test_keyboard_interrupt_retains_the_completed_outing_receipt(self):
        compare.plan(**self.request)
        plan_pin = original.sha(self.output / compare.PLAN)
        native_reader = reader.open_accepted_outing

        def interrupt_second(spec, *, labels):
            if spec.outing_id == "synthetic_final_2":
                first = read(self.output / compare.OUTING_RECEIPT.format("synthetic_final_1"))
                self.assertEqual(first["approved_plan_sha256"], plan_pin)
                raise KeyboardInterrupt
            return native_reader(spec, labels=labels)

        with patch.object(reader, "open_accepted_outing", side_effect=interrupt_second), self.assertRaises(KeyboardInterrupt):
            compare.score(approved_plan_sha256=plan_pin, **self.request)
        self.assertTrue(self.claim.is_file())
        self.assertFalse((self.output / compare.RESULT).exists())
        failure = read(self.output / budget.AFTER_CLAIM_FAILURE)
        self.assertEqual(failure["error_type"], "KeyboardInterrupt")
        self.assertEqual(list(failure["completed_outings"]), ["synthetic_final_1"])
