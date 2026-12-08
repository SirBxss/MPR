"""Regression tests for the sealed grid, training-only loading and evaluation barrier."""

import hashlib
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_continuous_rate as policy, planner_parameter_selection as a2
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.domain.recording_ingestion import RecordingIngestionError
from lane_residuals.io import a2_budget_pilot as reader, a2_continuous_rate as evidence
from lane_residuals.io import development_experiment as original
from lane_residuals.workflows import a2_continuous_rate as workflow
from lane_residuals.workflows.locked_development_export import write
from lane_residuals.workflows.planner_parameter_selection import sample_arms
from tests.io.parameter_selection_fixture import data, frozen_family, pack


class ContinuousRateWorkflowTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.family = frozen_family()
        self.fixture = data(self.root, self.family)

    def test_first_fold_contexts_and_held_data_exclusion(self):
        specs = []
        for block in self.fixture.blocks:
            archive_path = self.root / (block.outing_id + ".npz")
            archive_path.touch()
            specs.append(reader.Outing(
                block.outing_id, "a" * 64, archive_path, "b" * 64, len(block.y),
                {"estimate_source_time_ns_decimal": block.archive.arrays["estimate_source_time_ns_decimal"].tolist(),
                 "conditioned_sequence_offsets": block.offsets.tolist()},
            ))
        inputs = reader.PilotInputs("c" * 64, "d" * 64, (), self.fixture.ids[0],
                                    self.fixture.ids[-1], tuple(specs[1:-1]), specs[-1])
        calls = []

        def open_training(spec, *, labels):
            self.assertNotEqual(spec.outing_id, inputs.outer_held)
            calls.append((spec.outing_id, labels))
            block = self.fixture.blocks[self.fixture.ids.index(spec.outing_id)]
            return (block if labels else block.x), evidence.file_state(spec.archive)

        layout = self.fixture.plan["folds"][0]
        with patch.object(reader, "open_accepted_outing", side_effect=open_training):
            training = evidence.training_fold(inputs, SimpleNamespace(layout=layout))
        self.assertEqual(training.contexts, layout["training_contexts"])
        self.assertEqual(len(calls), 12)
        self.assertEqual(len(training.pool), layout["training_pool_rows"])
        self.assertNotIn(inputs.outer_held, training.labels)

    def test_result_reader_needs_selection_members_only(self):
        manifest = self.fixture.plan
        first = manifest["folds"][0]
        held = first["fold"]["validation_outing"]
        selection = {"test": "sealed training selection"}
        prefix = "parameter_selection/"
        files = {
            "selection_manifest.private.json": manifest,
            "design_report.private.json": {
                "revision": a2.REVISION, "status": "complete_parameter_selection_design_ready",
                "held_scoring_performed": False, "model_sampling_performed": False,
                "source": {"consumer_runtime_versions": {}},
                "manifest_sha256": reader.value_sha256(manifest), "fold_evidence": manifest["folds"],
            },
            "choices_frozen.private.json": {"held_scoring_started": False,
                "selection_file_sha256": {held: reader.value_sha256(selection)}},
            held + "_selection.private.json": selection,
            **{held + "_sampling_" + arm + ".private.json": {"arm": arm} for arm in a2.ARMS},
        }
        raw = pack({prefix + name: item for name, item in files.items()})
        path = self.root / "example.zip"
        path.write_bytes(raw)
        result = evidence.accepted_grid(path, hashlib.sha256(raw).hexdigest())
        self.assertEqual(result.selection, selection)
        self.assertEqual(tuple(result.draws), a2.ARMS)
        with self.assertRaisesRegex(RegistryError, "zip_digest"):
            evidence.accepted_grid(path, "0" * 64)

    def test_original_sampler_default_and_fresh_seed(self):
        data = np.random.default_rng(114).normal(size=(14, 21))
        conditions = np.zeros((3, 6))
        offsets = np.array([0, 3])
        first = sample_arms(data, conditions, offsets, self.family)
        exact = sample_arms(data, conditions, offsets, self.family, seed=a2.PROTOCOL["seed"])
        fresh = sample_arms(data, conditions, offsets, self.family, seed=policy.EVALUATION_SEED)
        for arm in a2.ARMS:
            np.testing.assert_array_equal(first[arm], exact[arm])
            self.assertEqual(np.array_equal(first[arm], fresh[arm]), arm == "zero_disturbance")

    def test_selection_digest_failure_precedes_grid_evaluation(self):
        bank = {arm: np.zeros((1, 3, 21)) for arm in a2.ARMS}
        training = SimpleNamespace(pool=bank[a2.ARMS[0]][0], conditions=np.zeros((3, 6)), offsets=np.array([0, 3]))
        accepted = SimpleNamespace(draws={arm: {} for arm in a2.ARMS})
        with patch.object(workflow, "sample_arms", return_value=bank), patch.object(a2, "grid_costs") as grid:
            with self.assertRaisesRegex(RecordingIngestionError, "original_draw_digest"):
                workflow._replay_effort_grid(training, self.family, accepted)
        grid.assert_not_called()

    def test_independent_sampling_waits_for_exact_seal(self):
        output = self.root / "run"
        output.mkdir()
        write(output / workflow.LANDSCAPE, {"status": workflow.FROZEN})
        write(output / workflow.GRID_PARITY, {})
        with patch.object(workflow, "_original_inputs", return_value=(None, output, {}, {}, None, None, None)), \
                patch.object(workflow, "sample_arms") as sample:
            with self.assertRaisesRegex(RegistryError, "input_digest_mismatch"):
                workflow.evaluate(choice_sha256="0" * 64, selection_zip=None, selection_sha256="1" * 64, flow_zip=None)
        sample.assert_not_called()


if __name__ == "__main__":
    unittest.main()
