"""Synthetic end-to-end coverage across the calibration and held-out boundary."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_joint_weights as joint, generic_cohort as cohort, planner_parameter_selection as a2
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.io import a2_budget_pilot as reader, a2_continuous_rate as rate_io
from lane_residuals.io import a2_matched_budget as evidence, development_experiment as original
from lane_residuals.workflows import a2_budget_pilot as prior, a2_continuous_rate as rate_workflow
from lane_residuals.workflows import a2_joint_weights as stage2, a2_matched_budget as workflow
from lane_residuals.workflows.locked_development_export import write
from tests.domain.test_a2_matched_budget import SOLVERS
from tests.workflows.test_a2_budget_pilot import PilotFixture


def _read(path):
    result, _ = original.pinned_json(path, original.sha(path))
    return result


@unittest.skipUnless(SOLVERS, "requires the joint-optimization extra")
class WorkflowTests(unittest.TestCase):
    def setUp(self):
        from importlib.metadata import version

        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        project = self.root / "project"
        project.mkdir()
        self.fixture = PilotFixture(project)
        self.output = self.root / "output"
        self.args = self.fixture.arguments(self.output)
        self.development_raw = "a" * 64
        index_path = self.index_path = self.fixture.checkpoint / "registry.json"
        index = _read(index_path)
        index["records"] = [{"raw_sha256": self.development_raw, "permanent_development_reservation": True,
                             "complete_publication_observed": True, "linked_development_exclusion": True,
                             "declared_physical_session_ids": ["development-session"], "source_declared_physical_session_ids": []}]
        index_path.write_bytes(original.encoded(index))
        req_path = self.fixture.experiment / "request.json"
        request = _read(req_path)
        request["expected_original_registry_sha256"] = original.sha(index_path)
        req_path.write_bytes(original.encoded(request))
        marker_path = self.fixture.experiment / "experiment.json"
        marker = _read(marker_path)
        marker["latest_registry_sha256"] = original.sha(index_path)
        marker["request_sha256"] = original.sha(req_path)
        marker_path.write_bytes(original.encoded(marker))
        self.args["experiment_sha256"] = original.sha(marker_path)
        inputs = reader.load_pinned_inputs(project, self.fixture.experiment, self.args["experiment_sha256"], self.args["archive_set_sha256"])
        from lane_residuals.domain import a2_budget_pilot as pilot
        records = {}
        for spec in (*inputs.calibration, inputs.audit_outing):
            conditions, _ = reader.open_accepted_outing(spec, labels=False)
            seqs = pilot.eligible_sequences(spec.outing_id, spec.rows["estimate_source_time_ns_decimal"], spec.offsets, conditions[:, 0])
            records[spec.outing_id] = [{**s.record(), "status": "eligible",
                                       "source_start_ns_decimal": spec.rows["estimate_source_time_ns_decimal"][s.start]}
                                      for s in seqs]
        fold = marker["folds"][0]
        contexts = a2.context_descriptors(records, fold["training_outings"])
        source = {"consumer_git_tree": "2" * 40, "consumer_runtime_source_sha256": "3" * 64,
                  "consumer_runtime_versions": {"fixture": "pinned"}}
        accepted = SimpleNamespace(layout={"fold": fold, "training_contexts": contexts, "saved_model_sha256": {}},
                                   flow_result_sha256="f" * 64, runtime_versions=source["consumer_runtime_versions"])
        for module, name, value in ((prior, "source_guard", source), (rate_io, "accepted_grid", accepted)):
            mock = patch.object(module, name, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)
        for name, value in (("STEP", 1.), ("SOBOL_POWER", 2)):
            mock = patch.object(joint, name, value)
            mock.start()
            self.addCleanup(mock.stop)
        selection = self.root / "selection.zip"
        selection.touch()
        self._make_stage2(selection, accepted, source, version)
        self._make_held()

    def _make_stage2(self, selection, accepted, source, version):
        folder = self.root / "stage2"
        folder.mkdir()
        producer = {**source, "consumer_git_tree": evidence.STAGE2_TREE, "consumer_runtime_source_sha256": evidence.STAGE2_RUNTIME}
        identity = rate_workflow._identity(self.args, producer, original.sha(selection), accepted)
        identity["solver_versions"] = {p: version(p) for p in ("casadi", "scipy")}
        landscape = folder / stage2.LANDSCAPE
        write(landscape, {"identity": identity, "status": stage2.FROZEN, "scope": joint.SCOPE, "protocol": joint.PROTOCOL,
                          "held_archive_opened": False, "independent_draws_generated": False,
                          "landscape": {"choices": {"empirical": {"selected_log2": [0., 0.]},
                                                    "empirical_windows": {"selected_log2": [1., -1.]}}}})
        evaluation = folder / stage2.EVALUATION
        write(evaluation, {"identity": identity, "status": stage2.COMPLETE, "scope": joint.SCOPE,
                           "held_archive_opened": False, "choice_sha256": original.sha(landscape)})
        self.args["pins"] = {"selection_zip": selection, "selection_sha256": original.sha(selection),
                             "stage2_directory": folder, "stage2_sha256": original.sha(landscape),
                             "stage2_evaluation_sha256": original.sha(evaluation)}

    def _make_held(self):
        folder = self.root / "held"
        folder.mkdir()
        lock_rows, archives = [], []
        for i in range(1, 6):
            oid, rid = f"unused_{i}", f"outside_recording_{i}"
            raw = f"{100 + i:064x}"
            lock_rows.append({"outing_id": oid, "session_id_private": oid, "raw_sha256": [raw], "cohort_role": "final_test",
                              "technically_eligible": True, "linked_development_exclusion": False, "possible_component_sha256": [raw]})
            dev = self.fixture.numeric_paths[self.fixture.outings[i]]
            with np.load(dev, allow_pickle=False) as archive:
                arrays = dict(archive)
            arrays["recording_id"] = np.full(len(arrays["recording_id"]), rid, dtype="<U48")
            arrays["residuals_m"] = arrays["residuals_m"] * .97
            numeric = folder / f"{oid}.npz"
            np.savez_compressed(numeric, **arrays)
            pin = original.sha(numeric)
            rows = folder / f"{oid}.json"
            write(rows, {"outing_id": oid, "archive_sha256": pin,
                         **{name: arrays[name].tolist() for name in (*reader.IDENTITIES, "conditioned_profile_indices",
                                                                      "conditioned_sequence_offsets")}})
            archives.append({"outing_id": oid, "producer_receipt_sha256": "b" * 64, "raw_sha256_by_recording": {rid: raw},
                             "numeric_path": numeric.name, "numeric_sha256": pin, "row_manifest_path": rows.name,
                             "row_manifest_sha256": original.sha(rows), "geometry_profile_count": len(arrays["residuals_m"])})
        self.lock = folder / "cohort.json"
        write(self.lock, {"contract_revision": cohort.REVISION, "status": "complete", "roles_assigned": True,
                          "cohort_lock_created": True, "required_final_count": len(lock_rows), "outings": lock_rows})
        self.manifest = folder / "held.private.json"
        write(self.manifest, {"revision": evidence.HELD_REVISION, "cohort_sha256": original.sha(self.lock),
                              "target": original.PROTOCOL["target"], "attestations": dict.fromkeys(evidence.ATTESTATIONS, True),
                              "registry_descendants": [], "outings": archives})
        self.args["pins"]["held_cohort_sha256"] = original.sha(self.lock)

    def _descendant(self, name, parent, **changes):
        path = self.root / name / "registry.json"
        path.parent.mkdir()
        write(path, {**_read(parent), "parent_registry_sha256": original.sha(parent), **changes})
        return path

    @staticmethod
    def _checkpoints(*paths):
        return [{"path": str(path), "sha256": original.sha(path)} for path in paths]

    def test_select_then_sealed_evaluation_and_optional_diagnostics(self):
        with patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened:
            result = workflow.select(held_cohort=self.lock, **self.args)
        self.assertEqual(result["status"], workflow.FROZEN)
        self.assertEqual(len(result["trials"]), 16)
        self.assertTrue(result["native_choice_parity"]["passed"])
        self.assertEqual(len(result["native_choice_parity"]["checked_choices"]), result["native_choice_parity"]["choices_checked"])
        plan = _read(self.output / workflow.PLAN)
        self.assertEqual(plan["held_roster"], {"outing_ids": [f"unused_{i}" for i in range(1, 6)], "reporting_mode": "inferential"})
        labelled = {call.args[0].outing_id for call in opened.call_args_list if call.kwargs["labels"]}
        self.assertEqual(labelled, set(self.fixture.outings[1:-1]))
        self.assertNotIn(self.fixture.outings[0], {call.args[0].outing_id for call in opened.call_args_list})
        choice_sha = original.sha(self.output / workflow.CHOICES)
        with patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened:
            with self.assertRaisesRegex(RegistryError, "input_digest_mismatch"):
                workflow.evaluate(choice_sha256="0" * 64, held_cohort=self.lock, held_manifest=self.manifest,
                                  held_manifest_sha256=original.sha(self.manifest), **self.args)
            opened.assert_not_called()
            manifest = _read(self.manifest)
            incomplete = self.manifest.with_name("incomplete.private.json")
            write(incomplete, {**manifest, "outings": manifest["outings"][:-1]})
            with self.assertRaisesRegex(RegistryError, "held_archive_exact_coverage"):
                workflow.evaluate(choice_sha256=choice_sha, held_cohort=self.lock, held_manifest=incomplete,
                                  held_manifest_sha256=original.sha(incomplete), **self.args)
            opened.assert_not_called()
            self.assertFalse((self.output / workflow.EVALUATION_CLAIM).exists())
            current = self._descendant("reviewed_current", self.index_path)
            updated = self.manifest.with_name("with-exposure-history.json")
            write(updated, {**manifest, "registry_descendants": self._checkpoints(current)})
            evaluated = workflow.evaluate(choice_sha256=choice_sha, held_cohort=self.lock, held_manifest=updated,
                                          held_manifest_sha256=original.sha(updated), **self.args)
            self.assertEqual({call.args[0].outing_id for call in opened.call_args_list}, {f"unused_{i}" for i in range(1, 6)})
        self.assertEqual(evaluated["status"], workflow.COMPLETE)
        self.assertEqual(evaluated["comparisons"]["outings"], 5)
        self.assertEqual(evaluated["exposure_registry"]["experiment_registry_sha256"], original.sha(self.index_path))
        self.assertEqual(evaluated["exposure_registry"]["checked_registry_sha256"], original.sha(current))
        self.assertEqual(_read(self.output / workflow.EVALUATION_CLAIM)["exposure_registry"], evaluated["exposure_registry"])
        self.assertEqual(original.sha(self.output / workflow.CHOICES), choice_sha)
        with self.assertRaises(FileExistsError):
            workflow.evaluate(choice_sha256=choice_sha, held_cohort=self.lock, held_manifest=self.manifest,
                              held_manifest_sha256=original.sha(self.manifest), **self.args)
        with patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened:
            diagnostic = workflow.diagnose(choice_sha256=choice_sha, **self.args)
        self.assertFalse(diagnostic["held_outcomes_opened"])
        self.assertEqual(len(diagnostic["result"]["focused_boundary_slice"]), 5)
        self.assertFalse(any(call.args[0].outing_id.startswith("unused_") for call in opened.call_args_list))

        failure_run = self.root / "failed_evaluation"
        failure_run.mkdir()
        for name in (workflow.PLAN, workflow.CHOICES):
            write(failure_run / name, (self.output / name).read_bytes())
        arguments = {**self.args, "output": failure_run, "choice_sha256": choice_sha, "held_cohort": self.lock}
        with patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened:
            for attempt in range(1, 3):
                with self.assertRaisesRegex(RegistryError, "held_archive_exact_coverage"):
                    workflow.evaluate(held_manifest=incomplete, held_manifest_sha256=original.sha(incomplete), **arguments)
                item = _read(failure_run / f"observed_evaluation_failure_before_claim_{attempt:03d}.private.json")
                self.assertEqual(item["phase"], "outcome_blind_roster_and_archive_metadata")
            opened.assert_not_called()
            self.assertFalse((failure_run / workflow.EVALUATION_CLAIM).exists())
            entry = manifest["outings"][0]
            row_path = self.manifest.parent / entry["row_manifest_path"]
            rows = _read(row_path)
            rows["candidate_index"][0] += 1
            write(row_path.with_name("broken-rows.json"), rows)
            entry["row_manifest_path"] = "broken-rows.json"
            entry["row_manifest_sha256"] = original.sha(row_path.with_name("broken-rows.json"))
            broken = self.manifest.with_name("broken-handoff.json")
            write(broken, manifest)
            with self.assertRaisesRegex(RegistryError, "budget_labelled_archive_binding"):
                workflow.evaluate(held_manifest=broken, held_manifest_sha256=original.sha(broken), **arguments)
            self.assertEqual(opened.call_count, 1)
            self.assertTrue((failure_run / workflow.EVALUATION_CLAIM).is_file())
            failed = _read(failure_run / workflow.AFTER_CLAIM_FAILURE)
            self.assertEqual(failed["phase"], "observed_residual_scoring")
            self.assertEqual(failed["message"], "budget_labelled_archive_binding")
            self.assertTrue((failure_run / "observed_evaluation_failure_before_claim_001.private.json").is_file())

        tampered = self.root / "tampered_native_choices"
        tampered.mkdir()
        write(tampered / workflow.PLAN, (self.output / workflow.PLAN).read_bytes())
        result["native_choice_parity"]["checked_choices"][0][1] = "unknown_arm"
        write(tampered / workflow.CHOICES, result)
        with patch.object(reader, "open_accepted_outing") as opened:
            with self.assertRaisesRegex(RegistryError, "matched_budget_native_seal_coverage"):
                workflow.evaluate(choice_sha256=original.sha(tampered / workflow.CHOICES), held_cohort=self.lock,
                                  held_manifest=self.manifest, held_manifest_sha256=original.sha(self.manifest),
                                  **{**self.args, "output": tampered})
            opened.assert_not_called()

    def test_metadata_roster_rejects_relabelled_development_and_exposure(self):
        report = workflow.inspect_held(held_cohort=self.lock, **self.args)
        self.assertEqual(report["held_outings"], 5)
        lock = _read(self.lock)
        lock["outings"][0]["raw_sha256"] = [self.development_raw]
        self.lock.write_bytes(original.encoded(lock))
        self.args["pins"]["held_cohort_sha256"] = original.sha(self.lock)
        with patch.object(reader, "open_accepted_outing") as opened:
            with self.assertRaisesRegex(RegistryError, "held_development_overlap"):
                workflow.inspect_held(held_cohort=self.lock, **self.args)
            with self.assertRaisesRegex(RegistryError, "held_development_overlap"):
                workflow.select(held_cohort=self.lock, **self.args)
            opened.assert_not_called()
        self.assertFalse((self.output / workflow.PLAN).exists())

    def test_late_registry_exposure_and_history_verified_without_held_payloads(self):
        _, _, verified, watched = workflow._setup(self.args, self.args["pins"])
        base = _read(self.index_path)
        manifest = _read(self.manifest)
        first = self._descendant("new_registry", self.index_path)
        second = self._descendant("following_registry", first)
        raw, = _read(self.lock)["outings"][0]["raw_sha256"]
        late = self._descendant("late_reservation", first,
                                records=[*base["records"], {**base["records"][0], "raw_sha256": raw}])
        bad = self._descendant("rewritten_history", first, events=base["events"][1:])
        numeric_pin = manifest["outings"][0]["numeric_sha256"]
        duplicate = self._descendant("late_publication", first,
                                    events=[*base["events"], {"kind": "archive", "files": {"numeric/residuals.npz": numeric_pin}}])
        cases = ((self._checkpoints(first, second), None),
                 (self._checkpoints(second), "registry_descendant_history"),
                 (self._checkpoints(first, bad), "registry_descendant_history"),
                 (self._checkpoints(first, late), "held_development_overlap"),
                 (self._checkpoints(first, duplicate), "held_numeric_identity"))
        with patch.object(reader, "open_accepted_outing") as opened:
            for index, (steps, error) in enumerate(cases):
                with self.subTest(error=error):
                    path = self.manifest.with_name(f"registry_case_{index}.json")
                    write(path, {**manifest, "registry_descendants": steps})
                    if error:
                        with self.assertRaisesRegex(RegistryError, error):
                            evidence.held_archives(self.lock, path, original.sha(path), verified, self.output, watched)
                    else:
                        archives, exposure = evidence.held_archives(self.lock, path, original.sha(path), verified, self.output, watched)
                        self.assertEqual(len(archives), 5)
                        self.assertEqual(exposure["checked_registry_sha256"], original.sha(second))
            opened.assert_not_called()

    def test_nonfinite_ar_draws_keep_the_empirical_arm_and_record_failure(self):
        draws = np.zeros((64, 3, 21))

        def windows(*args, exact_replay, **kwargs):
            exact_replay.fill(False)
            return draws

        block = SimpleNamespace(y=np.zeros((3, 21)))
        panel = SimpleNamespace(contexts=[None])
        with patch.object(workflow.pilot, "empirical_profiles", side_effect=windows):
            with patch.object(workflow.guarded, "_fit_panel", return_value=(np.full_like(draws, np.nan), {"fit_warnings": []})):
                sampling, banks = workflow._arms({"a": block}, ["a"], panel, np.zeros((3, 6)), [0, 3], self.output)
        self.assertEqual(set(banks), {"empirical_windows"})
        self.assertEqual(sampling["one_state_ar"]["status"], "fit_or_sampling_failed")
        self.assertEqual(sampling["one_state_ar"]["reason_private"], "nonfinite_ar_samples")


if __name__ == "__main__":
    unittest.main()
