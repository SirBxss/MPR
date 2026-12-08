"""Regression tests for the sealed grid, training-only loading and evaluation barrier."""

from functools import lru_cache
import hashlib
from pathlib import Path
import shutil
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
from lane_residuals.workflows import a2_budget_pilot as prior, a2_budget_study as historical
from lane_residuals.workflows import a2_continuous_rate as workflow
from lane_residuals.workflows.locked_development_export import write
from lane_residuals.workflows.planner_parameter_selection import sample_arms
from tests.io.parameter_selection_fixture import data, frozen_family, pack
from tests.workflows.test_a2_budget_study import synthetic_exposure


class HistoricalRateReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name)
        cls.fixture, cls.args, source, _ = synthetic_exposure(cls.root)
        cls.source = {
            **source, "consumer_git_tree": workflow.PR65_TREE,
            "consumer_runtime_source_sha256": workflow.PR65_RUNTIME,
        }
        # Exact results repeat at the same config and speed across every subset and arm.
        cls.control_map = staticmethod(lru_cache(maxsize=None)(a2.control_map_for_config))
        with (patch.object(prior, "source_guard", return_value=cls.source),
              patch.object(a2, "control_map_for_config", cls.control_map)):
            cls.study = historical.select(**cls.args)

    def replay(self, directory):
        with (patch.object(prior, "source_guard", return_value=self.source),
              patch.object(a2, "control_map_for_config", self.control_map)):
            return workflow._replay_rate_grid(
                {**self.args, "output": self.root / "continuous"}, directory,
                original.sha(directory / historical.CHOICES),
                self.args["exposure_receipt"], self.args["exposure_sha256"],
            )

    def test_replays_full_grid_when_every_arm_selected_one_candidate(self):
        candidates = self.study["fixed_rate_candidate_indices"]
        self.assertEqual(len(candidates), 3)
        self.assertEqual({row["candidate"] for subset in self.study["subsets"] for row in subset["choices"].values()},
                         {candidates[-1]})
        directory = self.args["output"]
        pinned_selection = original.sha(directory / historical.CHOICES)
        with patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened:
            replayed = self.replay(directory)
        self.assertEqual(replayed["grid_candidates"], candidates)
        self.assertEqual(len(replayed["reproduced_subsets"]), 16)
        for old, new in zip(self.study["subsets"], replayed["reproduced_subsets"]):
            self.assertEqual(new["64_and_32_candidate"],
                             {arm: [row["candidate"], row["prefix_candidate"]] for arm, row in old["choices"].items()})
        self.assertEqual({call.args[0].outing_id for call in opened.call_args_list}, set(self.fixture.outings[1:-1]))
        self.assertEqual(original.sha(directory / historical.CHOICES), pinned_selection)

    def test_explicit_rejection_of_partial_history_precedes_numeric_archive_access(self):
        directory = self.root / "partial"
        shutil.copytree(self.args["output"], directory)
        path = directory / historical.CHOICES
        frozen, _ = original.pinned_json(path, original.sha(path))
        subset = frozen["subsets"][0]
        subset["choices"]["one_state_ar"] = {"status": "fit_or_sampling_failed", "failure_type": "ValueError"}
        (directory / "subsets.private/01.private.json").write_bytes(original.encoded(subset))
        path.write_bytes(original.encoded(frozen))
        with patch.object(reader, "open_accepted_outing") as opened:
            with self.assertRaisesRegex(RegistryError, "continuous_rate_historical_requires_complete_ar_selections"):
                self.replay(directory)
        opened.assert_not_called()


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

    def test_shared_rate_matches_pr58_scoring_components_and_tracking(self):
        contexts = self.fixture.plan["folds"][0]["training_contexts"]
        speeds = np.full(contexts[-1]["stop_row"], 20.)
        rng = np.random.default_rng(854)
        zero = np.zeros((1, len(speeds), 21))
        original_draws = {"zero_disturbance": zero, **{
            arm: rng.normal(0, .04, (64, len(speeds), 21)) for arm in a2.ARMS[1:]
        }}
        grid = a2.grid_costs(original_draws, speeds, contexts)
        selection = a2.select_parameters(grid, [row["outing_id"] for row in contexts])
        diagnostics = selection["settings"]["draws_64_gate_0.20"]["nominal_diagnostics"]
        bank = {**original_draws, "empirical_windows": original_draws["empirical"]}
        point = policy.frozen_evaluator(bank, speeds, contexts, diagnostics["grid_best_tracking_by_outing"])(policy.DEFAULT)
        parity = workflow._shared_default_parity(point, selection)
        self.assertTrue(parity["passed"])
        self.assertEqual(parity["weight"], a2.BASE.weight_curvature_rate)
        selection["predicted_macro_metrics"][a2.DEFAULT][0][0][0] += .01
        with self.assertRaisesRegex(RegistryError, "continuous_rate_shared_default_macro_components"):
            workflow._shared_default_parity(point, selection)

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
