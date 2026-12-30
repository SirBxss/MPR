"""Successor-study binding, all-arm sampling and append-only selection coverage."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from lane_residuals.domain import a2_budget_pilot as pilot, a2_model_roster as roster
from lane_residuals.domain.artifact_registry import RegistryError
from lane_residuals.io import a2_budget_pilot as reader, a2_successor_holdout as holdout, development_experiment as original
from lane_residuals.workflows import a2_matched_budget as historical, a2_successor_budget as workflow
from lane_residuals.workflows.a2_successor_budget_models import fit_banks
from tests.workflows import test_a2_matched_budget as fixture


class ModelTrials(unittest.TestCase):
    def test_ar_checksum_difference_still_requires_exact_policy_and_loss_parity(self):
        names = ("empirical_windows", "one_state_ar")
        records = {name: {"status": "sampled", "draw_sha256": "a" * 64} for name in names}
        choices = {name: {"candidate": 0, "prefix_candidate": 1, "losses_by_candidate_full_and_prefix": [[10., 11.], [12., 9.]]}
                   for name in names}
        archive = {"sampling": {name: dict(row) for name, row in records.items()}, "choices": choices}
        records["one_state_ar"]["draw_sha256"] = "b" * 64
        proof = workflow._historical_parity(archive, records, choices)
        self.assertFalse(proof["one_state_ar"]["draw_sha256_matches"])
        changed = {**choices, "one_state_ar": {**choices["one_state_ar"], "prefix_candidate": 0}}
        with self.assertRaisesRegex(RegistryError, "successor_budget_historical_policy_parity_one_state_ar"):
            workflow._historical_parity(archive, records, changed)
        changed["one_state_ar"] = {**choices["one_state_ar"], "losses_by_candidate_full_and_prefix": [[10., 11.], [13., 9.]]}
        with self.assertRaisesRegex(RegistryError, "successor_budget_historical_loss_parity_one_state_ar"):
            workflow._historical_parity(archive, records, changed)
        records["empirical_windows"]["draw_sha256"] = "b" * 64
        with self.assertRaisesRegex(RegistryError, "successor_budget_historical_policy_parity_empirical_windows"):
            workflow._historical_parity(archive, records, choices)

    def test_selectors_refit_using_only_the_declared_labels(self):
        class Outside:
            @property
            def y(self):
                raise AssertionError("A label outside the declared budget was opened")
        rng = np.random.default_rng(20261230)
        length, count = 8, 21 * 8
        x = rng.normal(size=(count, 6))
        x[:, 0] += 16
        y = .05 * rng.normal(size=(count, 21)) + .005 * (x[:, 1, None] - x[:, 2, None])
        for offset in range(0, count, length):
            for index in range(offset + 1, offset + length):
                y[index] += .3 * y[index - 1]
        rows = np.arange(count)
        arrays = {"conditioned_profile_indices": rows, "recording_id": np.full(count, "calibration"),
                  "estimate_source_time_ns_decimal": ((rows + 1) * 100_000_000).astype(str),
                  "pair_index": rows, "estimate_message_index": rows}
        training = SimpleNamespace(outing_id="cal01", x=x, y=y, offsets=np.arange(0, count+1, length),
                                   archive=SimpleNamespace(arrays=arrays))
        sequence = pilot.Sequence("query01", 0, 0, length, (100_000_000,) * (length - 1))
        panel = pilot.Panel((sequence,), ({"cal01": [[0, 8, 16]]},), {})
        with TemporaryDirectory() as temp:
            path = Path(temp)
            sampling, banks = fit_banks({"cal01": training, "query01": Outside()}, ["cal01"], panel,
                                        x[-length:], np.array([0, length]), path, 1)
            self.assertEqual(set(sampling), set(roster.SELECTORS))
            self.assertEqual(set(banks), set(roster.SELECTORS))
            self.assertEqual(fixture._read(path / "conditional_flow.private.json")["state"]["training_rows"], count)
            self.assertTrue(fixture._read(path / "conditional_flow_solver.private.json")["passed"])
            self.assertTrue(sampling["frozen_cap_ar"]["coefficient_parity"]["passed"])


@unittest.skipUnless(fixture.SOLVERS, "requires the joint-optimization extra")
class SelectionBinding(unittest.TestCase):
    def test_seal_keeps_unavailable_arms_and_excludes_locked_outcomes(self):
        contexts = patch.object(fixture.a2, "CONTEXTS_PER_OUTING", 2)
        contexts.start()
        self.addCleanup(contexts.stop)
        old = fixture.WorkflowTests("test_select_then_sealed_evaluation_and_optional_diagnostics")
        self.addCleanup(old.doCleanups)
        old.setUp()
        prior = historical.select(held_cohort=old.lock, **old.args)
        project = old.args["project"]
        (project / "config/private").mkdir(parents=True)
        cohort = original.sha(old.lock)
        directory = project / holdout.LOCATION / cohort
        directory.mkdir(parents=True, mode=0o700)
        prior_plan = fixture._read(old.output / historical.PLAN)
        owner = b"{}\n"
        capture = {
            "revision": holdout.REVISION, "original_cohort_sha256": cohort,
            "original_experiment_sha256": old.args["experiment_sha256"],
            "historical_registry_chain_sha256": [original.sha(old.index_path)],
            "owner_request_sha256": sha256(owner).hexdigest(),
            "calibration": {"donor_outings": prior_plan["labelled_calibration_outings"],
                            "subsets": [row["calibration_outings"] for row in prior["trials"]],
                            "consulted_audit_outing": prior_plan["excluded_prior_outer_outing"],
                            "catalogue_count": len(prior_plan["catalogue"]), "context_count": len(prior_plan["contexts"]),
                            "query_outings": prior_plan["development_query_outings"],
                            "historical_plan_sha256": original.sha(old.output / historical.PLAN)},
            "consumed_holdouts": {"outings": ["old_final_1", "old_final_2"]},
            "outings": [{**row, "raw_sha256": row["raw_sha256"][0]} for row in fixture._read(old.lock)["outings"]],
            "capture_requires_sealed_policy_choices": True,
        }
        holdout._write(directory / holdout.DECLARATION, owner)
        holdout._write(directory / holdout.PLAN, original.encoded(capture))
        plan_pin = original.sha(directory / holdout.PLAN)
        holdout._write(directory / holdout.LOCK, original.encoded({
            "revision": holdout.REVISION, "status": "a2_successor_holdout_locked",
            "plan_sha256": plan_pin, "original_cohort_sha256": cohort, "observed_outings": 5,
            "owner_request_sha256": capture["owner_request_sha256"],
            "model_fit_authorized": False, "observed_read_authorized": False, "scoring_authorized": False,
        }))
        lock_pin = original.sha(directory / holdout.LOCK)
        holdout._write(directory.with_suffix(".sha256"), (lock_pin + "\n").encode())
        qualification = old.root / "qualified.zip"
        qualification.touch()
        admission = {"frozen_cap_ar": {"status": "eligible"}, "two_state_aiohmm": {"status": "ineligible"}}
        args = {**old.args, "output": old.root / "successor"}
        pins = args.pop("pins")
        kwargs = dict(args=args, pins=pins, qualification_path=qualification, qualification_pin=original.sha(qualification),
                      lock_pin=lock_pin, holdout_plan_pin=plan_pin,
                      historical_plan_path=old.output / historical.PLAN, historical_choices_path=old.output / historical.CHOICES,
                      historical_choices_pin=original.sha(old.output / historical.CHOICES))

        def study_banks(blocks, members, panel, conditions, offsets, path, index):
            sampling, banks = historical._arms(blocks, members, panel, conditions, offsets, path / "ar.private.json")
            for name in set(roster.SELECTORS) - set(sampling):
                if name == "conditional_flow" and index == 1:
                    sampling[name] = {"status": "fit_or_sampling_failed", "detail_private": "Synthetic numerical screen failure."}
                else:
                    sampling[name] = {"status": "sampled"}
                    banks[name] = banks[roster.REFERENCE]
            return sampling, banks

        with (patch.object(workflow.a2_model_roster, "_check_runtime", side_effect=lambda a, b: self.assertEqual(a, b)),
              patch.object(workflow, "load_qualified_variant", return_value=SimpleNamespace(admission=admission, plan_sha256="b" * 64)),
              patch.object(workflow, "fit_banks", side_effect=study_banks),
              patch.object(reader, "open_accepted_outing", wraps=reader.open_accepted_outing) as opened):
            with self.assertRaisesRegex(RegistryError, "successor_lock_ledger_mismatch"):
                workflow.prepare(**{**kwargs, "lock_pin": "0"*64})
            opened.assert_not_called()
            plan = workflow.prepare(**kwargs)
            self.assertTrue(all(not call.kwargs["labels"] for call in opened.call_args_list))
            self.assertEqual(plan["identity"]["successor_lock_sha256"], lock_pin)
            self.assertEqual(plan["protocol"]["reporting_mode"], "descriptive_five_outings")
            opened.reset_mock()
            with self.assertRaisesRegex(RegistryError, "experiment_input_digest_mismatch"):
                workflow.select(**kwargs, approved_plan_sha256="0"*64)
            opened.assert_not_called()
            approval = original.sha(args["output"] / workflow.PLAN)
            result = workflow.select(**kwargs, approved_plan_sha256=approval)
            labelled = {call.args[0].outing_id for call in opened.call_args_list if call.kwargs["labels"]}
            self.assertEqual(labelled, set(old.fixture.outings[1:-1]))
            self.assertEqual(result["status"], workflow.INCOMPLETE)
            self.assertFalse(result["custody_authorized"])
            self.assertEqual(len(result["calibration_trials"]), 16)
            self.assertEqual(result["unavailable_selector_trials"], [
                {"subset_index": 1, "arm": "conditional_flow", "status": "fit_or_sampling_failed"}])
            self.assertTrue(all(set(row["choices"]) == set(roster.ROSTER) for row in result["calibration_trials"]))
            with self.assertRaisesRegex(RegistryError, "successor_budget_preserve_attempt"):
                workflow.select(**kwargs, approved_plan_sha256=approval)
