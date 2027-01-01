"""Verify the successor pipeline on five synthetic, separate recordings."""

import json
import unittest
from unittest.mock import patch

from lane_residuals.domain import a2_matched_budget as budget, a2_model_roster as roster
from lane_residuals.domain import a2_successor_observed as report
from lane_residuals.io import a2_budget_pilot as reader, a2_successor_choices as choices, a2_successor_screen as screen
from lane_residuals.io import artifact_registry as registry
from lane_residuals.io.a2_successor_reservation import reserved_raws
from lane_residuals.workflows import a2_successor_budget as selection, a2_successor_observed as workflow
from lane_residuals.workflows import numeric_export
from tests.io import test_a2_successor_holdout as holding
from tests.workflows import test_a2_blind_handoff as blind_fixture, test_numeric_export as native


def _read(path):
    return json.loads(path.read_bytes())


def _selection(project, study, capture, lock_pin, holdout_pin):
    rows = roster.roster({"frozen_cap_ar": {"status": "eligible"}, "two_state_aiohmm": {"status": "ineligible"}})
    identity = {"source": {"consumer_git_tree": choices.CHOICES_TREE,
                          "consumer_runtime_source_sha256": choices.CHOICES_RUNTIME,
                          "consumer_runtime_versions": {"python": "3.12.0"}},
                "original_experiment_sha256": capture["original_experiment_sha256"],
                "original_cohort_sha256": capture["original_cohort_sha256"],
                "successor_lock_sha256": lock_pin, "successor_holdout_plan_sha256": holdout_pin,
                "historical_budget_plan_sha256": capture["calibration"]["historical_plan_sha256"]}
    graph = {"protocol": selection.PROTOCOL, "identity": identity, "model_roster": rows}
    subsets = [{"subset_index": i, "budget": len(members), "outing_ids": members}
               for i, members in enumerate(capture["calibration"]["subsets"], 1)]
    catalogue = [[0., 0.]]
    plan = {**graph, "status": selection.READY, "owner_statement": selection.OWNER_STATEMENT,
            "calibration_labels_decoded": False, "locked_evaluation_outings": [r["outing_id"] for r in capture["outings"]],
            "historical_panel": {"catalogue": catalogue}, "calibration_subsets": subsets}
    plan_pin = holding.write(study / selection.PLAN, plan)
    claim = {"approved_plan_sha256": plan_pin, "successor_lock_sha256": lock_pin,
             "status": "claimed_preserve_attempt", "owner_statement": selection.OWNER_STATEMENT,
             "source": {**identity["source"], "consumer_git_commit": "c" * 40}}
    key = reader.value_sha256({"successor_lock_sha256": lock_pin, "protocol": selection.PROTOCOL})
    holding.write(project / "data/catalog/private/a2_successor_budget_attempts" / f"{key}.private.json", claim)
    holding.write(study / "training_claim.private.json", claim)
    trials = []
    for subset in subsets:
        index = subset["subset_index"]
        supported = {"status": "selected", "candidate": 0, "prefix_candidate": 0, "prefix_agrees": True,
                     "coordinates": catalogue[0]}
        trials.append({**subset, "calibration_outings": subset["outing_ids"],
                       "choices": {**rows, **dict.fromkeys(roster.SELECTORS, supported)},
                       "sampling": {arm: {"status": "sampled", "draw_sha256": "a" * 64} for arm in roster.SELECTORS},
                       "historical_two_arm_parity": {arm: {"draw_sha256_matches": True} for arm in budget.ARMS},
                       "native_parity": {"passed": True, "choices_checked": len(roster.SELECTORS),
                                         "additional_distinct_prefix_choices_checked": 0,
                                         "checked_choices": sorted([index, arm, 0, 0] for arm in roster.SELECTORS)}})
    result = {**graph, "status": selection.COMPLETE, "approved_plan_sha256": plan_pin, "observed_outcomes_opened": False,
              "custody_authorized": False, "catalogue_sha256": reader.value_sha256(catalogue),
              "calibration_trials": trials, "unavailable_selector_trials": []}
    choice_pin = holding.write(study / selection.CHOICES, result)
    return plan_pin, choice_pin


class SuccessorObservedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = []
        for start in (1200, 6200, 9200, 12200, 24200):
            source = native.NumericExportTests()
            cls.addClassCleanup(source.doCleanups)
            source.setUp()
            fixture = source.fixture
            fixture.raw = fixture.root / f"synthetic-{start}" / "input.mcap"
            fixture.raw.parent.mkdir()
            times = tuple(start * holding.SECOND + (i // 5) * 1_250_000_000 + (i % 5) * 100_000_000 for i in range(501))
            source.prepare(times=times)
            paths = [fixture.directory / "registration.json", fixture.directory / "source_specification.json",
                     fixture.args.preserved_inventory_report, fixture.args.preserved_decode_report,
                     source.arguments.preserved_readiness_report]
            metadata = dict(zip(screen.LINEAGE.values(), (p.read_bytes() for p in paths)))
            metadata.update({"source_specification.json": fixture.source.read_bytes(), "run.log": b"synthetic\n"})
            cls.sources.append((source, _read(paths[0])["recordings"][0], metadata))
        producer = cls.sources[0][0].ready["runtime_source_sha256"]
        reviewed = patch.object(registry.policy, "REVIEWED_NUMERIC_PRODUCERS",
                                (*registry.policy.REVIEWED_NUMERIC_PRODUCERS, producer))
        reviewed.start()
        cls.addClassCleanup(reviewed.stop)

    def setUp(self):
        fixture = holding.SuccessorHoldoutTests()
        self.addCleanup(fixture.doCleanups)
        fixture.sources = self.sources
        fixture.setUp()
        (fixture.project / ".gitignore").write_text("data/\noutputs/diagnostics/private/\n")
        self.fixture = fixture
        self.lock = fixture.execute("lock")
        self.capture = _read(fixture.output / holding.api.PLAN)
        self.study = fixture.root / "selection"
        plan, seal = _selection(fixture.project, self.study, self.capture, self.lock["lock_sha256"], self.lock["plan_sha256"])
        self.output = fixture.project / "outputs/diagnostics/private/successor_observed"
        self.output.parent.mkdir(exist_ok=True)
        self.args = {"project": fixture.project, "original": fixture.paths.experiment.parent, "study": self.study,
                     "screen_path": fixture.paths.screen, "output": self.output, "expected_tree": "a" * 40, "expected_runtime": "b" * 64,
                     "pins": {"cohort": fixture.cohort_pin, "lock": self.lock["lock_sha256"], "holdout_plan": self.lock["plan_sha256"],
                              "selection_plan": plan, "choices": seal}}
        source = self.fixture.source_identity
        guarded = patch.object(workflow, "source_guard", return_value=source)
        guarded.start()
        self.addCleanup(guarded.stop)

    def test_reserved_roster_blocks_registry_import_and_direct_development_export(self):
        first_source, identity, _ = self.sources[0]
        self.assertIn(identity["raw_sha256"], reserved_raws(self.fixture.project))
        manifest_path = self.fixture.root / "attempted_development_import.json"
        holding.write(manifest_path, {"contract_revision": registry.policy.MANIFEST_REVISION, "registrations": [],
                      "relationships": [], "additional_authorizations": [],
                      "archives": [{"registration_directory": str(first_source.fixture.directory)}]})
        with self.assertRaisesRegex(ValueError, "registry_successor_holdout_reserved"):
            registry.import_evidence(manifest_path, project_root=self.fixture.project,
                                     output_directory=self.fixture.private / "reserved_import")
        with patch.object(first_source.arguments, "output_directory", self.output), patch.object(numeric_export, "sha256_stream") as raw_read:
            with self.assertRaisesRegex(ValueError, "numeric_successor_holdout_reserved"):
                numeric_export.run_export(first_source.arguments)
            raw_read.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_pins_custody_and_common_contexts_precede_real_synthetic_scoring(self):
        with patch.object(workflow.blind, "_capture", wraps=workflow.blind._capture) as capture:
            planned = workflow.run("plan", **self.args)
            self.assertEqual((planned["outings"], planned["roster_rows"], planned["unique_policy_points"]), (5, 18, 1))
            capture.assert_not_called()
            wrong = {**self.args, "pins": {**self.args["pins"], "choices": "1" * 64}}
            with self.assertRaisesRegex(ValueError, "experiment_input_digest_mismatch"):
                workflow.run("capture", **wrong)
            capture.assert_not_called()
            plan = planned["plan_sha256"]
            template = self.output / workflow.CUSTODY_TEMPLATE
            with self.assertRaisesRegex(ValueError, "blind_export_custody_facts_unconfirmed"):
                workflow.run("capture", **self.args, approved_plan=plan, custody=template,
                             custody_pin=registry.sha(template.read_bytes()))
            capture.assert_not_called()
            self.assertFalse((self.output / workflow.CAPTURE_CLAIM).exists())
            custody = self.fixture.root / "signed.json"
            pin = holding.write(custody, blind_fixture._custody_document(plan))
            captured = workflow.run("capture", **self.args, approved_plan=plan, custody=custody, custody_pin=pin)
            self.assertEqual(capture.call_count, 5)
        self.assertEqual(captured["status"], workflow.CAPTURED)
        self.assertEqual(set(captured["selected_sequences"].values()), {12})
        opened = reader.open_accepted_outing

        def guarded_open(spec, *, labels):
            self.assertEqual((self.output / workflow.SCORE_CLAIM).exists(), labels)
            return opened(spec, labels=labels)

        with patch.object(reader, "open_accepted_outing", side_effect=guarded_open) as mocked:
            with self.assertRaisesRegex(ValueError, "experiment_input_digest_mismatch"):
                workflow.run("score", **self.args, approved_plan=plan, manifest_pin="1" * 64)
            mocked.assert_not_called()
            scored = workflow.run("score", **self.args, approved_plan=plan, manifest_pin=captured["manifest_sha256"])
            self.assertEqual([call.kwargs["labels"] for call in mocked.call_args_list], [False] * 5 + [True] * 5)
        self.assertEqual(scored["status"], workflow.COMPLETE)
        self.assertTrue(scored["admitted_comparison_complete"])
        self.assertEqual(scored["supported_outings"], 5)
        result = _read(self.output / workflow.RESULT)
        self.assertEqual(set(result["budgets"]["1"]), set(roster.ROSTER))
        self.assertEqual(result["budgets"]["1"]["two_state_aiohmm"]["status"], "ineligible")
        self.assertEqual(result["budgets"]["1"]["three_state_aiohmm"]["status"], "unsupported")
        for arm in budget.ARMS:
            self.assertEqual(result["budgets"]["1"][arm]["descriptive"]["equal_outing_mean"], 0.)
        with self.assertRaisesRegex(ValueError, "successor_observed_score_already_started"):
            workflow.run("score", **self.args, approved_plan=plan, manifest_pin=captured["manifest_sha256"])


class SuccessorReportingTests(unittest.TestCase):
    def test_missing_selector_and_nominal_gate_remain_explicit(self):
        rows = roster.roster({"frozen_cap_ar": {"status": "eligible"}, "two_state_aiohmm": {"status": "ineligible"}})
        selected = {arm: {"status": "selected", "candidate": 0} for arm in roster.SELECTORS}
        trials = [{"budget": size, "subset_index": index, "choices": {**rows, **selected}}
                  for index, size in enumerate((1, 3, 5), 1)]
        trials[0]["choices"]["conditional_flow"] = {"status": "fit_or_sampling_failed"}
        common = {"observed": {"loss": 12.}, "nominal": {"failures": []}}
        scores = {str(i): {"policies": {"0": common, roster.FIXED: common}} for i in range(5)}
        comparisons = selection.PROTOCOL["observed_comparisons"]
        result = report.summarize(trials, scores, rows, comparisons)
        self.assertFalse(result["primary"]["descriptive_efficiency_signal"])
        self.assertEqual(result["budgets"]["1"]["conditional_flow"]["status"], "incomplete_selector_trials")
        self.assertIsNone(result["budgets"]["1"]["conditional_flow"]["descriptive"])
        scores["0"]["policies"]["0"] = {**common, "nominal": {"failures": ["synthetic_nominal_failure"]}}
        result = report.summarize(trials, scores, rows, comparisons)
        self.assertEqual(result["budgets"]["1"]["one_state_ar"]["status"], "nominal_gate_failed")
        self.assertIsNone(result["primary"]["descriptive_efficiency_signal"])
        self.assertEqual(result["budgets"]["1"]["one_state_ar"]["descriptive"]["equal_outing_mean"], 0.)
