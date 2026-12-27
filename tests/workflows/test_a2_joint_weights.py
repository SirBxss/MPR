"""Exercise the joint selection and independent-bank evidence boundary."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_continuous_rate as rate, a2_joint_weights as joint
from lane_residuals.domain import a2_matched_budget as catalogue, a2_model_roster as model_roster
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.io import a2_budget_pilot as reader, a2_continuous_rate as evidence
from lane_residuals.io import development_experiment as original
from lane_residuals.io.a2_matched_budget import STAGE2_RUNTIME, STAGE2_TREE
from lane_residuals.io.a2_model_roster import QualifiedVariant
from lane_residuals.workflows import a2_continuous_rate as prior, a2_joint_weights as workflow
from lane_residuals.workflows import a2_model_roster as roster
from lane_residuals.workflows.locked_development_export import write
from tests.domain.test_a2_joint_weights import SOLVER_INSTALLED
from tests.io.parameter_selection_fixture import data, frozen_family


def sample(pool, conditions, offsets, family, checkpoint=None, *, seed):
    del pool, offsets, family
    result = {rate.ARMS[0]: np.zeros((1, len(conditions), 21))}
    rng = np.random.default_rng(seed)
    for arm in rate.ARMS[1:-1]:
        result[arm] = rng.normal(0., .025, (64, len(conditions), 21))
    if checkpoint:
        for arm, values in result.items():
            checkpoint(arm, values)
    return result


@unittest.skipUnless(SOLVER_INSTALLED, "install the joint-optimization extra")
class JointEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.stage1 = self.root / "stage1"
        self.stage1.mkdir()
        family = frozen_family()
        self.family = family
        fixture = data(self.root, family)
        self.experiment = self.root / "experiment"
        self.experiment.mkdir()
        write(self.experiment / "experiment.json", fixture.marker)
        for name in ("request.json", "row_manifest.json"):
            write(self.experiment / name, {})
        registry = self.root / "registry"
        registry.mkdir()
        write(registry / "registry.json", {})
        specs, blocks = [], {}
        for block in fixture.blocks[1:]:
            path = self.root / (block.outing_id + ".npz")
            path.touch()
            specs.append(reader.Outing(
                block.outing_id, "a" * 64, path, "b" * 64, len(block.y),
                {"estimate_source_time_ns_decimal": block.archive.arrays["estimate_source_time_ns_decimal"].tolist(),
                 "conditioned_sequence_offsets": block.offsets.tolist()},
            ))
            blocks[block.outing_id] = block
        experiment_pin = original.sha(self.experiment / "experiment.json")
        self.archives = reader.PilotInputs(experiment_pin, "c" * 64, (self.experiment, registry),
                                           fixture.ids[0], fixture.ids[-1], tuple(specs[:-1]), specs[-1])
        runtime = {"python": "3.12.3"}
        self.accepted = SimpleNamespace(
            layout=fixture.plan["folds"][0], flow_result_sha256="e" * 64, runtime_versions=runtime,
            selection={"settings": {"draws_64_gate_0.20": {"nominal_diagnostics": {}}}},
        )
        self.args = dict(output=self.root / "joint", archive_set_sha256="c" * 64, experiment_sha256=experiment_pin)
        self.source = {"consumer_git_tree": STAGE2_TREE, "consumer_runtime_source_sha256": STAGE2_RUNTIME,
                       "consumer_runtime_versions": runtime}
        earlier = {**self.source, "consumer_git_tree": workflow.STAGE1_TREE,
                   "consumer_runtime_source_sha256": workflow.STAGE1_RUNTIME}
        self.old_identity = prior._identity(self.args, earlier, "f" * 64, self.accepted)
        self.open_calls = []

        def open_training(spec, *, labels):
            self.open_calls.append(spec.outing_id)
            block = blocks[spec.outing_id]
            return (block if labels else block.x), evidence.file_state(spec.archive)

        def start_mock():
            return (self.archives, self.args["output"], self.source, {}, self.accepted,
                    fixture.marker, self.root / "unused.zip")

        for parent, key, options in (
            (reader, "open_accepted_outing", dict(side_effect=open_training)),
            (evidence, "frozen_family", dict(return_value=family)),
            (prior, "sample_arms", dict(side_effect=sample)),
            (prior, "_original_inputs", dict(side_effect=lambda *_: start_mock())),
            (workflow.guarded, "_recheck", dict()),
            (joint, "STEP", dict(new=1.)),
            (joint, "SOBOL_POWER", dict(new=3)),
        ):
            mock = patch.object(parent, key, **options)
            mock.start()
            self.addCleanup(mock.stop)
        self.training = evidence.training_fold(self.archives, self.accepted)
        t = self.training
        nominal = self.accepted.selection["settings"]["draws_64_gate_0.20"]["nominal_diagnostics"]
        scorer = catalogue.CalibrationScorer(t.layout, t.conditions, t.offsets)
        nominal["grid_best_tracking_by_outing"] = scorer.anchor.tolist()
        sampler, sampling = self._rate_bank(rate.PROTOCOL["selection_seed"])
        self.landscape = rate.inspect_landscape(sampler)
        self.assertTrue(self.landscape["matched_grid_available"])
        parity_path = self.stage1 / prior.GRID_PARITY
        write(parity_path, {"effort_grid_arrays_exact": True, "held_archive_opened": False,
                            "shared_default_evaluator_parity": {"passed": True},
                            "historical_rate": {"reproduced_subsets": list(range(16))}})
        path = self.stage1 / prior.LANDSCAPE
        write(path, {"status": prior.FROZEN, "identity": self.old_identity, "protocol": rate.PROTOCOL,
                     "scope": rate.SCOPE, "held_archive_opened": False, "independent_draws_generated": False,
                     "sampling": sampling, "landscape": self.landscape, "grid_parity_sha256": original.sha(parity_path)})
        self.args.update(stage1_directory=self.stage1, stage1_landscape_sha256=original.sha(path),
                         selection_zip=self.root / "unused.zip", selection_sha256="f" * 64)

    def _rate_bank(self, seed):
        t = self.training
        common, _ = prior._bank_with_windows(t, sample(t.pool, t.conditions, t.offsets, None, seed=seed), seed)
        return (rate.frozen_evaluator(common, t.conditions[:, 0], t.contexts, prior._tracking_anchor(self.accepted)),
                {arm: prior._draw_receipt(arm, values, seed) for arm, values in common.items()})

    def _seal_stage1_evaluation(self):
        fresh, receipts = self._rate_bank(rate.EVALUATION_SEED)
        path = self.stage1 / prior.EVALUATION
        write(path, {"status": prior.COMPLETE, "identity": self.old_identity, "scope": rate.SCOPE,
                     "choice_sha256": self.args["stage1_landscape_sha256"], "held_archive_opened": False,
                     "uncertainty_unit": "monte_carlo_draw", "sampling": receipts,
                     "comparisons": rate.evaluate_frozen(self.landscape, fresh)})
        return original.sha(path)

    def test_select_replays_grid_and_fresh_reads_require_joint_seal(self):
        self.open_calls.clear()
        selected = workflow.select(**self.args)
        self.assertEqual(selected["status"], workflow.FROZEN)
        self.assertFalse(selected["independent_draws_generated"])
        output = self.args["output"]
        gradients, _ = original.pinned_json(output / workflow.GRADIENT, selected["gradient_sha256"])
        self.assertEqual({tuple(row["log2"]) for row in gradients["checks"]},
                         {tuple(row["log2"]) for row in gradients["native_rollout_parity"]["checks"]})
        proof_path = output / workflow.NATIVE_PARITY
        proof, raw = original.pinned_json(proof_path, selected["selected_native_parity_sha256"])
        self.assertEqual({tuple(row["selected_log2"]) for row in selected["landscape"]["choices"].values()},
                         {tuple(row["log2"]) for row in proof["checks"] if row["feasible"]})
        self.assertEqual(set(self.open_calls), {row.outing_id for row in (*self.archives.calibration, self.archives.audit_outing)})
        self.assertNotIn(self.archives.outer_held, self.open_calls)
        self.open_calls.clear()
        with patch.object(workflow, "_bank", wraps=workflow._bank) as sample_bank:
            with self.assertRaisesRegex(RegistryError, "input_digest_mismatch"):
                workflow.evaluate(**self.args, choice_sha256="0" * 64, stage1_evaluation_sha256="1" * 64)
            choice_sha256 = original.sha(output / workflow.LANDSCAPE)
            proof_path.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(RegistryError, "input_digest_mismatch"):
                workflow.evaluate(**self.args, choice_sha256=choice_sha256, stage1_evaluation_sha256="1" * 64)
            sample_bank.assert_not_called()
        proof_path.write_bytes(raw)
        self.assertFalse(self.open_calls)
        report = workflow.evaluate(**self.args, choice_sha256=choice_sha256,
                                   stage1_evaluation_sha256=self._seal_stage1_evaluation())
        self.assertEqual(report["status"], workflow.COMPLETE)
        self.assertTrue(report["stage1_native_evaluation_exact_replay"])
        self.assertLess(report["stage1_joint_slice_max_error"], 1e-10)
        self.assertEqual(set(report["comparisons"]), set(rate.ARMS))
        self.assertNotIn(self.archives.outer_held, self.open_calls)

    def test_matched_roster_seals_before_sampling_the_common_bank(self):
        workflow.select(**self.args)
        stage2 = self.args["output"]
        landscape_pin = original.sha(stage2 / workflow.LANDSCAPE)
        stage1_evaluation_pin = self._seal_stage1_evaluation()
        workflow.evaluate(**self.args, choice_sha256=landscape_pin, stage1_evaluation_sha256=stage1_evaluation_pin)

        flow, qualification = (self.root / name for name in ("flow.zip", "qualification.zip"))
        for path in (flow, qualification, self.args["selection_zip"]):
            path.touch()
        output = self.root / "roster"
        args = {**self.args, "output": output, "experiment": self.experiment, "flow_zip": flow,
                "qualification_zip": qualification, "qualification_sha256": original.sha(qualification),
                "stage2_directory": stage2, "stage2_sha256": landscape_pin,
                "stage1_evaluation_sha256": stage1_evaluation_pin,
                "stage2_evaluation_sha256": original.sha(stage2 / workflow.EVALUATION)}
        source = {**self.source, "consumer_git_tree": "synthetic_roster"}
        admission = {"frozen_cap_ar": {"status": "eligible"},
                     "two_state_aiohmm": {"status": "ineligible", "reasons": ["incomplete_fold_qualification"]}}
        variant = QualifiedVariant(self.family.temporal.one_state, admission, "a" * 64, "b" * 64)
        self.open_calls.clear()
        with patch.object(roster.guarded, "_setup", return_value=(self.archives, output, source)), \
                patch.object(evidence, "accepted_grid", return_value=self.accepted), \
                patch.object(roster, "load_qualified_variant", return_value=variant), \
                patch.object(prior, "_bank_with_windows", wraps=prior._bank_with_windows) as banks:
            choices = roster.select(**args)
            self.assertEqual(choices["status"], roster.FROZEN)
            self.assertFalse(choices["evaluation_draws_generated"])
            self.assertFalse(choices["held_archive_opened"])
            self.assertEqual(set(choices["selections"]), set(model_roster.SELECTORS))
            self.assertEqual([call.args[2] for call in banks.call_args_list], [joint.PROTOCOL["selection_seed"]])
            choice_pin = original.sha(output / roster.CHOICES)
            banks.reset_mock()
            self.open_calls.clear()
            with self.assertRaisesRegex(RegistryError, "input_digest_mismatch"):
                roster.evaluate(**args, choice_sha256="0" * 64)
            banks.assert_not_called()
            self.assertFalse(self.open_calls)
            self.assertFalse((output / roster.RESULT).exists())
            result = roster.evaluate(**args, choice_sha256=choice_pin)
            self.assertEqual([call.args[2] for call in banks.call_args_list],
                             [joint.PROTOCOL["evaluation_seed"], model_roster.EVALUATION_SEED])
            self.assertEqual(result["status"], roster.COMPLETE)
            self.assertEqual(result["choice_sha256"], choice_pin)
            self.assertEqual(result["roster"], choices["roster"])
            self.assertTrue(result["historical_independent_scores_replayed"])
            self.assertFalse(result["held_archive_opened"])
            self.assertEqual(set(result["scores"]), {*model_roster.SELECTORS, model_roster.FIXED})
            saved, _ = original.pinned_json(output / roster.RESULT, original.sha(output / roster.RESULT))
            self.assertEqual(saved, result)
            with self.assertRaises(FileExistsError):
                roster.evaluate(**args, choice_sha256=choice_pin)
        training_ids = {row.outing_id for row in (*self.archives.calibration, self.archives.audit_outing)}
        self.assertEqual(set(self.open_calls), training_ids)


if __name__ == "__main__":
    unittest.main()
