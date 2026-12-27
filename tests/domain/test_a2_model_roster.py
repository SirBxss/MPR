"""Matched control invariants and paired policy scoring across the full roster."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import numpy as np

from lane_residuals.domain import a2_budget_pilot as pilot, a2_matched_budget as catalogue
from lane_residuals.domain import a2_continuous_rate as rate, a2_model_roster as study, planner_parameter_selection as a2
from lane_residuals.domain.a2_joint_dynamics import native_config
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.io import development_experiment as original
from lane_residuals.workflows import a2_model_roster as workflow
from lane_residuals.workflows.locked_development_export import write
from tests.domain.test_a2_matched_budget import SOLVERS
from tests.io.parameter_selection_fixture import frozen_family


class ModelRosterTests(unittest.TestCase):
    def test_control_banks_preserve_expected_profiles_and_prefix_marginals(self):
        rng = np.random.default_rng(42)
        offsets = np.array([0, 3, 7])
        conditions = np.zeros((7, 6))
        conditions[:, 0] = 15.
        old = {rate.ARMS[0]: np.zeros((1, 7, 21)),
               **{name: rng.normal(0., .05, (study.DRAWS, 7, 21)) for name in rate.ARMS[1:]}}
        family = frozen_family()
        result = study.selection_banks(old, conditions, offsets, family.unconditional, family.temporal.one_state, 9)
        self.assertEqual(tuple(result), study.SELECTORS)
        self.assertTrue(all(result[name] is values for name, values in old.items()))
        for parent, shuffled in (("one_state_ar", "one_state_ar_permuted"),
                                 ("stationary_ar", "stationary_ar_permuted"),
                                 (study.REFERENCE, "empirical_windows_shuffled")):
            np.testing.assert_array_equal(result[parent][:, offsets[:-1]], result[shuffled][:, offsets[:-1]])
            self.assertFalse(np.array_equal(result[parent], result[shuffled]))
            for count in (study.PREFIX, study.DRAWS):
                for j in range(len(conditions)):
                    self.assertEqual(sorted(map(tuple, result[parent][:count, j])),
                                     sorted(map(tuple, result[shuffled][:count, j])))
        for a, b in zip(result["frozen_cap_ar"], result["frozen_cap_ar_time_shuffled"]):
            for lo, hi in zip(offsets[:-1], offsets[1:]):
                self.assertEqual(sorted(map(tuple, a[lo:hi])), sorted(map(tuple, b[lo:hi])))

    @unittest.skipUnless(SOLVERS, "requires the joint-optimization extra")
    def test_all_eligible_policies_share_the_reference_bank(self):
        sequence = pilot.Sequence("synthetic", 0, 0, 3, (99_000_000, 101_000_000))
        panel = pilot.Panel((sequence,), ({},), {})
        conditions = np.zeros((3, 6))
        conditions[:, 0] = [20., 16., 21.]
        scorer = catalogue.CalibrationScorer(panel, conditions, np.array([0, 3]))
        draws = np.random.default_rng(17).normal(0., .05, (study.DRAWS, 3, 21))
        candidate = (1.3, .7)
        choices = {name: {"coordinates": (0., 0.) if name == study.REFERENCE else candidate}
                   for name in study.SELECTORS}
        result = study.score_reference(scorer, choices, draws, lambda _z: {"failures": []})
        self.assertEqual(set(result), {*study.SELECTORS, study.FIXED})
        native = a2.rollout_costs_for_config(draws, conditions[:, 0], sequence.intervals(),
                                            native_config(candidate), a2.TASKS)
        self.assertAlmostEqual(result["frozen_cap_ar"]["common_bank_components"]["loss"], native["loss"].mean())
        self.assertEqual(result["frozen_cap_ar"], result["stationary_ar"])
        self.assertEqual(result[study.FIXED]["common_bank_minus_intact_selection"]["loss_difference"], 0.)

    def test_roster_keeps_ineligible_and_unmatched_models(self):
        entries = study.roster({"frozen_cap_ar": {"status": "eligible"},
                                "two_state_aiohmm": {"status": "ineligible", "qualified_folds": 0}})
        self.assertEqual(tuple(entries), study.ROSTER)
        self.assertEqual(entries["two_state_aiohmm"]["status"], "ineligible")
        self.assertEqual(entries["three_state_aiohmm"]["status"], "unsupported")
        with self.assertRaisesRegex(RegistryError, "unexpected_pr77_admission"):
            study.roster({"frozen_cap_ar": {"status": "ineligible"}, "two_state_aiohmm": {"status": "ineligible"}})

    def test_only_python_patch_may_differ_before_exact_replay(self):
        pinned = {"python": "3.12.3", "numpy": "2.5.1"}
        workflow._check_runtime({**pinned, "python": "3.12.16"}, pinned)
        for changed in ({"python": "3.13.1"}, {"numpy": "2.3.0"}):
            with self.assertRaisesRegex(RegistryError, "replay_runtime"):
                workflow._check_runtime({**pinned, **changed}, pinned)

    def test_choice_seal_covers_roster_and_evaluation_inputs(self):
        admission = {"frozen_cap_ar": {"status": "eligible"}, "two_state_aiohmm": {"status": "ineligible"}}
        stage1, stage2 = "1" * 64, "2" * 64
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / workflow.CHOICES
            core = SimpleNamespace(output=path.parent, watched={}, identity={"fixture": True},
                                   qualification=SimpleNamespace(admission=admission))
            report = {"status": workflow.FROZEN, "scope": study.PROTOCOL["scope"],
                      "stage1_evaluation_sha256": stage1, "stage2_evaluation_sha256": stage2,
                      "identity": core.identity, "protocol": study.PROTOCOL, "roster": study.roster(admission),
                      "evaluation_draws_generated": False, "held_archive_opened": False,
                      "catalogue": [[0., 0.]], "selections": {
                          name: {"status": "selected", "candidate": 0, "coordinates": [0., 0.]}
                          for name in study.SELECTORS}}
            write(path, report)
            pin = original.sha(path)
            self.assertEqual(tuple(workflow._read_choices(core, pin, stage1, stage2)[1]), study.SELECTORS)
            with self.assertRaisesRegex(RegistryError, "sealed_choices_required"):
                workflow._read_choices(core, pin, stage1, "3" * 64)
            path.write_bytes(original.encoded({**report, "evaluation_draws_generated": True}))
            with self.assertRaisesRegex(RegistryError, "sealed_choices_required"):
                workflow._read_choices(core, original.sha(path), stage1, stage2)


if __name__ == "__main__":
    unittest.main()
