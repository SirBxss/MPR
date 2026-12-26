"""Replay the original a2 benchmark, seal matched choices and score a fresh common bank."""

from dataclasses import dataclass, replace
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np

from ..domain import a2_continuous_rate as rate, a2_joint_weights as joint
from ..domain import a2_matched_budget as catalogue, a2_model_roster as study
from ..domain.a2_joint_dynamics import JointEvaluator, native_config
from ..domain.artifact_registry import require
from ..io import a2_continuous_rate as rate_evidence, artifact_registry as registry, development_experiment as original
from ..io.a2_budget_pilot import PilotInputs
from ..io.a2_matched_budget import STAGE2_RUNTIME, STAGE2_TREE
from ..io.a2_model_roster import QualifiedVariant, load_qualified_variant
from ..io.numeric_export_inputs import equal
from ..io.recording_ingestion import file_state
from . import a2_budget_pilot as guarded, a2_continuous_rate as prior, a2_joint_weights as historical
from .locked_development_export import write

CHOICES = "matched_model_choices.private.json"
RESULT = "matched_model_comparison.private.json"
FROZEN = "a2_matched_model_choices_frozen"
COMPLETE = "a2_matched_model_comparison_complete"


@dataclass
class Inputs:
    output: Path
    stage2_directory: Path
    stage2: dict
    stage1_slice: dict
    identity: dict
    watched: dict
    archives: PilotInputs
    accepted: rate_evidence.AcceptedGrid
    marker: dict
    flow_zip: Path
    qualification: QualifiedVariant


def _check_runtime(current: dict, archived: dict) -> None:
    # This study admits a Python patch release only with exact original draw-hash
    # replay. Dependency versions and the Python major/minor remain pinned.
    current_python = current["python"].split(".")[:2]
    archived_python = archived["python"].split(".")[:2]
    require(current_python == archived_python
            and {k: v for k, v in current.items() if k != "python"} ==
                {k: v for k, v in archived.items() if k != "python"}, "model_roster_replay_runtime")


def _prepare(args):
    archives, output, source = guarded._setup(args)
    directory = original.metadata_path(args["stage2_directory"])
    selection_zip = original.metadata_path(args["selection_zip"])
    flow_zip = original.metadata_path(args["flow_zip"])
    qualification_path = original.metadata_path(args["qualification_zip"])
    registry.separate_output(output, [directory, selection_zip, flow_zip, qualification_path])
    experiment = original.metadata_path(args["experiment"])
    watched = {p: file_state(p) for p in (selection_zip, flow_zip, qualification_path, experiment / "experiment.json",
                                          experiment / "request.json", experiment / "row_manifest.json",
                                          archives.protected[1] / "registry.json")}
    accepted = rate_evidence.accepted_grid(selection_zip, args["selection_sha256"])
    marker, _ = original.pinned_json(experiment / "experiment.json", args["experiment_sha256"])
    _check_runtime(source["consumer_runtime_versions"], accepted.runtime_versions)
    identity = prior._identity(args, source, args["selection_sha256"], accepted)
    identity.update(solver_versions={name: version(name) for name in ("casadi", "scipy")},
                    stage1_landscape_sha256=args["stage1_landscape_sha256"])
    stage2_sha256 = args["stage2_sha256"]
    stage2 = historical._read_pinned(directory / historical.LANDSCAPE, stage2_sha256, watched)
    producer = stage2["identity"]["source"]
    equal(stage2["identity"], {**identity, "source": producer}, "model_roster_stage2_identity")
    require(producer["consumer_git_tree"] == STAGE2_TREE and producer["consumer_runtime_source_sha256"] == STAGE2_RUNTIME
            and producer["consumer_runtime_versions"] == accepted.runtime_versions, "model_roster_stage2_source")
    require(stage2["status"] == historical.FROZEN and stage2["scope"] == joint.SCOPE
            and stage2["held_archive_opened"] is False and stage2["independent_draws_generated"] is False,
            "model_roster_stage2_selection_required")
    equal(stage2["protocol"], joint.PROTOCOL, "model_roster_stage2_protocol")
    slice_proof = historical._read_pinned(directory / historical.SLICE, stage2["stage1_slice_sha256"], watched)
    gradients = historical._read_pinned(directory / historical.GRADIENT, stage2["gradient_sha256"], watched)
    parity = historical._read_pinned(directory / historical.NATIVE_PARITY, stage2["selected_native_parity_sha256"], watched)
    coordinates = {tuple(row["selected_log2"]) for row in stage2["landscape"]["choices"].values()}
    require(slice_proof["passed"] is True and slice_proof["exact_native_search_replay"] is True
            and gradients["passed"] is True and gradients["native_rollout_parity"]["passed"] is True
            and parity["passed"] is True and coordinates == {tuple(row["log2"]) for row in parity["checks"] if row["feasible"]},
            "model_roster_stage2_numeric_proofs_required")
    qualification_sha256 = args["qualification_sha256"]
    variant = load_qualified_variant(qualification_path, qualification_sha256, marker,
                                     args["experiment_sha256"], accepted, accepted.runtime_versions)
    identity.update(stage2_landscape_sha256=stage2_sha256, qualification_zip_sha256=qualification_sha256,
                    qualification_plan_sha256=variant.plan_sha256, frozen_cap_model_sha256=variant.model_sha256,
                    replay_producer_runtime=accepted.runtime_versions)
    return Inputs(output, directory, stage2, slice_proof, identity, watched, archives, accepted, marker, flow_zip, variant)


def _check_original_selection(inputs: Inputs, evaluator_args) -> dict:
    rate_landscape = rate.inspect_landscape(rate.frozen_evaluator(*evaluator_args))
    anchors = joint.stage1_choices(rate_landscape)
    equal(anchors, inputs.stage1_slice["choices_log2"], "model_roster_original_stage1_choices_changed")
    require(len(rate_landscape["points"]) == inputs.stage1_slice["points"], "model_roster_original_stage1_points_changed")
    evaluator = JointEvaluator(*evaluator_args)
    slice_check = joint.verify_stage1_slice(evaluator, rate_landscape)
    choices = inputs.stage2["landscape"]["choices"]
    require(set(choices) == set(joint.PROTOCOL["arms"]), "model_roster_original_selector_count")
    errors = {}
    for arm, choice in choices.items():
        z = tuple(choice["selected_log2"])
        require(tuple(choice["stage1_log2"]) == anchors[arm], "model_roster_stage2_stage1_anchor_changed")
        point = evaluator(z, arm=arm)
        loss = float(point.metrics(arm, study.DRAWS)[-1, 0])
        require(point.nominal.feasible and not evaluator.native_gate(z)
                and np.isclose(loss, choice["training_loss"], rtol=joint.PARITY_RTOL, atol=joint.PARITY_ATOL),
                "model_roster_original_joint_selection_changed")
        errors[arm] = abs(loss - choice["training_loss"])
    return {"stage1_slice": slice_check, "stage2_selected_loss_max_abs_error_by_arm": errors}


def _scorer(training, accepted):
    scorer = catalogue.CalibrationScorer(training.layout, training.conditions, training.offsets)
    anchor = np.asarray(prior._tracking_anchor(accepted))
    require(np.allclose(scorer.anchor, anchor, rtol=joint.PARITY_RTOL, atol=joint.PARITY_ATOL),
            "model_roster_nominal_tracking_anchor_changed")
    scorer.anchor = anchor
    packed = [replace(seq, start=int(lo), stop=int(hi))
              for seq, lo, hi in zip(training.layout.contexts, training.offsets[:-1], training.offsets[1:])]

    @lru_cache(maxsize=None)
    def native_gate(z):
        return catalogue.native_nominal(packed, training.conditions[:, 0], native_config(z), anchor)

    return scorer, native_gate


def select(*, stage2_evaluation_sha256, stage1_evaluation_sha256, **args):
    """Use one nominal-gated catalogue to select a policy for every admissible law."""
    core, started = _prepare(args), perf_counter()
    rows = study.roster(core.qualification.admission)
    core.output.mkdir(mode=0o700, exist_ok=False)
    phase = "original_selection_replay"
    try:
        print("Replaying the original Stage 1 slice and Stage 2 selections.", flush=True)
        seed = study.PROTOCOL["selection_seed"]
        old_bank, training, receipts, exposure, timing = historical._bank(core, seed, core.stage2["sampling"])
        evaluator_args = historical._evaluator_args(core, old_bank, training)
        proof = _check_original_selection(core, evaluator_args)

        phase = "matched_catalogue_selection"
        print("Selecting every eligible policy on the same nominal-gated catalogue.", flush=True)
        family = rate_evidence.frozen_family(core.flow_zip, core.accepted, core.marker,
                                              core.identity["original_experiment_sha256"])
        frozen = core.qualification.state
        equal(frozen.transform_source.to_dict(), family.temporal.gaussian.to_dict(), "model_roster_frozen_fold_transform")
        bank = study.selection_banks(old_bank, training.conditions, training.offsets, family.unconditional, frozen, seed)
        sampling = {arm: prior._draw_receipt(arm, values, seed) for arm, values in bank.items()}
        equal({arm: sampling[arm] for arm in old_bank}, receipts, "model_roster_original_bank_changed")
        scorer, native_gate = _scorer(training, core.accepted)
        candidates = catalogue.feasible_catalogue(scorer.gate)
        zero = bank["zero_disturbance"]
        bank["zero_disturbance"] = np.broadcast_to(zero, (study.DRAWS, *zero.shape[1:]))
        chosen = catalogue.select_calibration(scorer, candidates, bank,
                                               lambda i: not native_gate(candidates[i])["failures"])
        guarded._recheck(args, core.identity["source"], core.watched)
        report = {"status": FROZEN, "protocol": study.PROTOCOL, "identity": core.identity,
                  "stage1_evaluation_sha256": stage1_evaluation_sha256, "stage2_evaluation_sha256": stage2_evaluation_sha256,
                  "scope": study.SCOPE, "roster": rows, "original_replay": proof, "catalogue": candidates,
                  "selections": chosen, "selection_sampling": sampling, "selection_window_replay": exposure,
                  "contexts": len(training.contexts), "frames": len(training.conditions), "timings": timing,
                  "evaluation_draws_generated": False, "held_archive_opened": False,
                  "seconds": perf_counter() - started}
        write(core.output / CHOICES, report)
        return report
    except (Exception, KeyboardInterrupt) as error:
        write(core.output / "selection_failure.private.json",
              {"phase": phase, "error_type": type(error).__name__, "message": str(error)})
        raise


def _read_choices(core, pin, stage1_evaluation, stage2_evaluation):
    report = historical._read_pinned(core.output / CHOICES, pin, core.watched)
    require(report["status"] == FROZEN and report["scope"] == study.SCOPE
            and report["stage1_evaluation_sha256"] == stage1_evaluation
            and report["stage2_evaluation_sha256"] == stage2_evaluation
            and report["evaluation_draws_generated"] is False and report["held_archive_opened"] is False,
            "model_roster_sealed_choices_required")
    equal(report["identity"], core.identity, "model_roster_choice_identity_changed")
    equal(report["protocol"], study.PROTOCOL, "model_roster_choice_protocol_changed")
    equal(report["roster"], study.roster(core.qualification.admission), "model_roster_arm_roster_changed")
    require(set(report["selections"]) == set(study.SELECTORS), "model_roster_frozen_selector_coverage")
    choices = {arm: report["selections"][arm] for arm in study.SELECTORS}
    candidates = report["catalogue"]
    require(all(row["status"] == "selected" and type(row["candidate"]) is int
                and 0 <= row["candidate"] < len(candidates) and row["coordinates"] == candidates[row["candidate"]]
                for row in choices.values()), "model_roster_choice_outside_catalogue")
    return report, choices


def evaluate(*, choice_sha256, stage2_evaluation_sha256, stage1_evaluation_sha256, **args):
    """Replay historical independent scores, then score the frozen policies on a fresh common bank."""
    core, started = _prepare(args), perf_counter()
    if any((core.output / name).exists() or (core.output / name).is_symlink()
           for name in (RESULT, "evaluation_failure.private.json")):
        raise FileExistsError(core.output / RESULT)
    report, choices = _read_choices(core, choice_sha256, stage1_evaluation_sha256, stage2_evaluation_sha256)
    phase = "original_evaluation_replay"
    try:
        print("Replaying the sealed Stage 2 independent scores, including the Stage 1 baselines.", flush=True)
        stage2 = core.stage2
        old = historical._read_pinned(core.stage2_directory / historical.EVALUATION,
                                      stage2_evaluation_sha256, core.watched)
        equal(old["identity"], stage2["identity"], "model_roster_original_evaluation_identity")
        require(old["status"] == historical.COMPLETE and old["scope"] == study.SCOPE
                and old["choice_sha256"] == core.identity["stage2_landscape_sha256"]
                and old["stage1_evaluation_sha256"] == stage1_evaluation_sha256
                and old["stage1_native_evaluation_exact_replay"] is True and old["held_archive_opened"] is False,
                "model_roster_original_evaluation_scope")
        old_bank, training, _, _, _ = historical._bank(core, joint.PROTOCOL["evaluation_seed"], old["sampling"])
        evaluator_args = historical._evaluator_args(core, old_bank, training)
        evaluator = JointEvaluator(*evaluator_args)
        anchors = {arm: tuple(row) for arm, row in core.stage1_slice["choices_log2"].items()}
        scores = joint.score_frozen(evaluator, stage2["landscape"]["choices"], anchors)
        equal(scores, old["comparisons"], "model_roster_original_joint_evaluation_changed")

        phase = "fresh_common_reference"
        print("Scoring every frozen policy on a fresh common intact-window bank.", flush=True)
        scorer, native_gate = _scorer(training, core.accepted)
        seed = study.EVALUATION_SEED
        reference, exposure = prior._bank_with_windows(training, {}, seed)
        draws = reference[study.REFERENCE]
        sampling = prior._draw_receipt(study.REFERENCE, draws, seed)
        require(seed not in (joint.PROTOCOL["selection_seed"], joint.PROTOCOL["evaluation_seed"])
                and sampling["draw_array_sha256"] not in (report["selection_sampling"][study.REFERENCE]["draw_array_sha256"],
                                                         old["sampling"][study.REFERENCE]["draw_array_sha256"]),
                "model_roster_fresh_reference_required")
        scored = study.score_reference(scorer, choices, draws, native_gate)
        guarded._recheck(args, core.identity["source"], core.watched)
        result = {"status": COMPLETE, "protocol": study.PROTOCOL, "identity": core.identity, "scope": study.SCOPE,
                  "choice_sha256": choice_sha256, "stage2_evaluation_sha256": stage2_evaluation_sha256,
                  "roster": report["roster"], "historical_independent_scores_replayed": True,
                  "reference_sampling": sampling,
                  "reference_window_replay": exposure, "scores": scored, "held_archive_opened": False,
                  "seconds": perf_counter() - started}
        write(core.output / RESULT, result)
        return result
    except (Exception, KeyboardInterrupt) as error:
        write(core.output / "evaluation_failure.private.json",
              {"phase": phase, "error_type": type(error).__name__, "message": str(error)})
        raise
