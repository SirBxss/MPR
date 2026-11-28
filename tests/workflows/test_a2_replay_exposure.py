"""Exercise the sampler probabilities and the pinned metadata-only preflight."""

from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_budget_pilot as pilot, a2_rate_design as rate, a2_replay_exposure as exposure
from lane_residuals.domain import planner_parameter_selection as a2
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.io import a2_budget_pilot as reader, development_experiment as original
from lane_residuals.workflows import a2_budget_pilot as prior, a2_rate_design as rate_workflow
from lane_residuals.workflows import a2_repeated_budget as support, a2_replay_exposure as workflow
from lane_residuals.workflows.locked_development_export import write
from tests.workflows.test_a2_budget_pilot import PilotFixture
from tests.workflows.test_a2_repeated_budget import NarrowPilotFixture


class ReplayProbabilityTests(unittest.TestCase):
    def test_exact_replay_probability_matches_enumerated_sampler_paths(self):
        target = pilot.Sequence("a", 0, 0, 3, (100_000_000,) * 2)
        donors = {"a": [(0,), (3, 4, 5)], "b": [(0, 1, 2, 3, 4)]}
        panel = pilot.Panel((target,), (donors,), {})
        labels = {"a": np.arange(9), "b": 10 + np.arange(9)}
        actual = Fraction()
        for outing_index, sequences in enumerate(donors.values()):
            for sequence_index, starts in enumerate(sequences):
                for start_index, _ in enumerate(starts):
                    with (
                        patch.object(pilot, "DRAWS", 1),
                        patch.object(pilot.np.random, "default_rng") as generator,
                    ):
                        generator.return_value.integers.side_effect = (outing_index, sequence_index, start_index)
                        sampled = pilot.empirical_profiles(panel, labels)
                    if np.array_equal(sampled[0], labels["a"][:3]):
                        actual += Fraction(1, len(donors) * len(sequences) * len(starts))
        self.assertEqual(exposure.probability(target, donors, ["a", "b"]), actual)
        self.assertEqual(actual, Fraction(1, 4))
        self.assertNotEqual(actual, Fraction(1, 9))
        self.assertEqual(exposure.probability(target, donors, ["b"]), Fraction(0))
        self.assertEqual(exposure.probability(target, {"a": [(0,)]}, ["a"]), Fraction(1))
        with self.assertRaisesRegex(RegistryError, "replay_self_window_must_be_the_entire_original_sequence"):
            exposure.probability(target, {"a": [(0, 1)]}, ["a"])

    def test_macro_probability_weights_outings_equally_even_if_context_counts_differ(self):
        contexts = tuple(pilot.Sequence(oid, i, 3 * i, 3 * i + 3, (100_000_000,) * 2)
                         for i, oid in enumerate(("a", "b", "b")))
        panel = pilot.Panel(contexts, ({"a": [(0,)]}, {"a": [(0,)]}, {"a": [(0,)]}), {})
        subset = {"budget": 1, "outing_ids": ["a"], "frames": 3, "sequences": 1,
                  "common_panel_self_donation": {"share_of_eligible_windows": 1 / 3, "self_only_context_count": 1}}
        report, = exposure.exposure(panel, [subset])
        self.assertEqual(report["macro_probability"]["value"], .5)
        self.assertEqual(report["certain_context_indices"], [0])
        self.assertEqual(report["expected_exact_draws_across_all_contexts"]["value"], pilot.DRAWS)


class ReplayPreflightTests(unittest.TestCase):
    def setup_receipts(self, root, fixture_type):
        project = root / "project"
        project.mkdir()
        fixture = fixture_type(project)
        runtime = {"consumer_runtime_versions": {"numpy": "fixture"}}
        source60 = {**runtime, "consumer_git_tree": rate_workflow.PR60_TREE,
                    "consumer_runtime_source_sha256": rate_workflow.PR60_RUNTIME}
        source62 = {**runtime, "consumer_git_tree": support.PR62_TREE,
                    "consumer_runtime_source_sha256": support.PR62_RUNTIME}
        source63 = {**runtime, "consumer_git_tree": workflow.PR63_TREE,
                    "consumer_runtime_source_sha256": workflow.PR63_RUNTIME}
        args = fixture.arguments(root / "pr60")
        with patch.object(prior, "source_guard", return_value=source60):
            report60 = prior.preflight(**args)
        preflight = args["output"] / prior.PREFLIGHT
        inputs = reader.load_pinned_inputs(project, fixture.experiment, args["experiment_sha256"],
                                           args["archive_set_sha256"])
        plan, panel, covariates, _ = prior._preflight_plan(inputs)
        args["output"] = root / "pr62"
        args["output"].mkdir()
        rate_receipt = args["output"] / rate_workflow.EXTENSION_RECEIPT
        write(rate_receipt, {
            "source": source62, "status": rate_workflow.EXTENSION_COMPLETE,
            "revision": rate_workflow.EXTENSION_REVISION, "protocol": rate.EXTENSION_PROTOCOL,
            "design": rate.diagnose(panel, covariates, plan["nominal"], extend_upper=True),
            "pr60_preflight_sha256": original.sha(preflight),
            "panel_donor_index_sha256": report60["design"]["panel_donor_index_sha256"],
            "experiment_sha256": args["experiment_sha256"], "accepted_archive_set_sha256": args["archive_set_sha256"],
            "calibration_budget_selection_authorized": False, "residual_arrays_decoded": False,
            "model_fit_attempted": False, "outer_held_numeric_opened": False, "inner_audit_numeric_opened": False,
        })
        args.update(output=root / "pr63", preflight=preflight, preflight_sha256=original.sha(preflight),
                    rate_receipt=rate_receipt, rate_receipt_sha256=original.sha(rate_receipt))
        with patch.object(prior, "source_guard", return_value=source63):
            self.assertEqual(support.preflight(**args)["status"], support.READY)
        support_receipt = args["output"] / support.RECEIPT
        spec = inputs.audit_outing
        speeds, _ = reader.open_accepted_outing(spec, labels=False)
        audit_sequences = pilot.spread(prior._sequence_metadata(spec, speeds), a2.CONTEXTS_PER_OUTING)
        times = spec.rows["estimate_source_time_ns_decimal"]
        manifest = {
            "revision": a2.REVISION,
            "folds": [{
                "fold": {"validation_outing": inputs.outer_held, "training_outings": fixture.outings[1:]},
                "training_contexts": [
                    {"outing_id": s.outing, "original_sequence_index": s.index, "frame_count": s.length,
                     "interval_ns": list(s.intervals_ns), "original_start_row": s.start, "original_stop_row": s.stop,
                     "source_start_ns_decimal": times[s.start]} for s in audit_sequences
                ],
            }],
        }
        args["output"] = root / "result"
        manifest_dir = root / "manifest"
        manifest_dir.mkdir()
        manifest_path = manifest_dir / "accepted.json"
        write(manifest_path, manifest)
        args.update(support_receipt=support_receipt, support_receipt_sha256=original.sha(support_receipt),
                    evaluation_manifest=manifest_path, evaluation_manifest_sha256=original.sha(manifest_path))
        spec.archive.unlink()
        self.assertFalse(fixture.numeric_paths[inputs.outer_held].exists())
        return args, source63, inputs, manifest

    def test_preflight_replays_support_and_never_opens_audit_or_residual_arrays(self):
        with TemporaryDirectory() as temp:
            args, source, inputs, _ = self.setup_receipts(Path(temp), PilotFixture)
            with (
                patch.object(prior, "source_guard", return_value=source),
                patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened,
                patch.object(reader, "_read_member", wraps=reader._read_member) as members,
            ):
                with self.assertRaisesRegex(RegistryError, "experiment_input_digest_mismatch"):
                    workflow.preflight(**{**args, "support_receipt_sha256": "0" * 64})
                opened.assert_not_called()
                result = workflow.preflight(**args)
                self.assertEqual(result["status"], workflow.READY)
                target = result["development_evaluation_target"]
                self.assertEqual((target["sequence_count"], target["frame_count"]), (12, 72))
                self.assertTrue(target["disjoint_from_every_calibration_subset"])
                self.assertEqual(target["outing_id"], inputs.audit)
                self.assertEqual(result["coverage"]["common_context_count"], 60)
                self.assertEqual([sum(row["budget"] == b for row in result["subset_exposure"])
                                  for b in pilot.BUDGETS], [5, 10, 1])
                self.assertTrue(all(len(row["per_context_probability"]) == 60 for row in result["subset_exposure"]))
                self.assertEqual([call.args[0] for call in opened.call_args_list], list(inputs.calibration))
                self.assertTrue(all(call.kwargs == {"labels": False} for call in opened.call_args_list))
                self.assertEqual({call.args[1] for call in members.call_args_list}, set(reader.METADATA))
                with self.assertRaises(FileExistsError):
                    workflow.preflight(**args)
                self.assertEqual(opened.call_count, 5)

    def test_bad_target_clock_overlap_and_resealed_support_mismatch_are_rejected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            args, source, inputs, manifest = self.setup_receipts(root, PilotFixture)
            with self.assertRaisesRegex(RegistryError, "replay_evaluation_overlaps_calibration"):
                workflow._evaluation_target(inputs, manifest, "unused", [{"outing_ids": [inputs.audit]}])
            altered = deepcopy(manifest)
            altered["folds"][0]["training_contexts"][0]["interval_ns"][0] += 1
            changed_manifest = args["evaluation_manifest"].with_name("altered.json")
            write(changed_manifest, altered)
            with patch.object(prior, "source_guard", return_value=source):
                with self.assertRaisesRegex(RegistryError, "replay_evaluation_source_clock_parity"):
                    workflow.preflight(**{**args, "evaluation_manifest": changed_manifest,
                                          "evaluation_manifest_sha256": original.sha(changed_manifest)})
                previous, _ = original.pinned_json(args["support_receipt"], args["support_receipt_sha256"])
                changed_support = args["support_receipt"].with_name("altered.json")
                write(changed_support, {**previous, "common_panel_sha256": "0" * 64})
                with self.assertRaisesRegex(ValueError, "replay_pr63_full_receipt_parity"):
                    workflow.preflight(**{**args, "support_receipt": changed_support,
                                          "support_receipt_sha256": original.sha(changed_support)})
            self.assertFalse(args["output"].exists())

    def test_thin_panel_saves_a_stop_receipt_without_changing_the_bank(self):
        with TemporaryDirectory() as temp:
            args, source, _, _ = self.setup_receipts(Path(temp), NarrowPilotFixture)
            with patch.object(prior, "source_guard", return_value=source):
                report = workflow.preflight(**args)
            self.assertEqual(report["status"], workflow.STOPPED)
            self.assertEqual(report["stop_reasons"], ["calibration_outing_below_common_context_floor"])
            self.assertFalse(report["calibration_budget_selection_authorized"])
            self.assertTrue((args["output"] / workflow.RECEIPT).is_file())
