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
        index_path = self.fixture.checkpoint / "registry.json"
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
                              "outings": archives})
        self.args["pins"]["held_cohort_sha256"] = original.sha(self.lock)

    def test_select_then_sealed_evaluation_and_optional_diagnostics(self):
        with patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened:
            result = workflow.select(**self.args)
        self.assertEqual(result["status"], workflow.FROZEN)
        self.assertEqual(len(result["trials"]), 16)
        self.assertTrue(result["native_choice_parity"]["passed"])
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
            evaluated = workflow.evaluate(choice_sha256=choice_sha, held_cohort=self.lock, held_manifest=self.manifest,
                                          held_manifest_sha256=original.sha(self.manifest), **self.args)
            self.assertEqual({call.args[0].outing_id for call in opened.call_args_list}, {f"unused_{i}" for i in range(1, 6)})
        self.assertEqual(evaluated["status"], workflow.COMPLETE)
        self.assertEqual(evaluated["comparisons"]["outings"], 5)
        self.assertEqual(original.sha(self.output / workflow.CHOICES), choice_sha)
        with self.assertRaises(FileExistsError):
            workflow.evaluate(choice_sha256=choice_sha, held_cohort=self.lock, held_manifest=self.manifest,
                              held_manifest_sha256=original.sha(self.manifest), **self.args)
        with patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened:
            diagnostic = workflow.diagnose(choice_sha256=choice_sha, **self.args)
        self.assertFalse(diagnostic["held_outcomes_opened"])
        self.assertEqual(len(diagnostic["result"]["focused_boundary_slice"]), 5)
        self.assertFalse(any(call.args[0].outing_id.startswith("unused_") for call in opened.call_args_list))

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
            opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
