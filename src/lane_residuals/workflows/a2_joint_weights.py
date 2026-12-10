"""Replay Stage 1 and seal the joint choices before evaluating fresh draws."""

from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
import time

import numpy as np

from ..domain import a2_continuous_rate as rate, a2_joint_weights as joint
from ..domain.a2_joint_dynamics import JointEvaluator
from ..domain.artifact_registry import require
from ..io.a2_budget_pilot import PilotInputs
from ..io import a2_continuous_rate as evidence, artifact_registry as registry, development_experiment as original
from ..io.numeric_export_inputs import equal
from ..io.recording_ingestion import file_state
from . import a2_budget_pilot as guarded, a2_continuous_rate as prior
from .locked_development_export import write

STAGE1_TREE = "1c7655183133d57d59713f716b91d1a3b9d0448c"
STAGE1_RUNTIME = "72d3b0ad3621b94920c66c15b26fda2d5fb9e646469ab9b2b07728a6f805b628"
SLICE = "stage1_slice.private.json"
GRADIENT = "gradient_check.private.json"
NATIVE_PARITY = "selected_native_parity.private.json"
LANDSCAPE = "joint_landscape.private.json"
EVALUATION = "joint_independent_draw_evaluation.private.json"
FROZEN = "a2_joint_weight_landscape_frozen"
COMPLETE = "a2_joint_independent_draw_evaluation_complete"


@dataclass
class Inputs:
    output: Path
    stage1_directory: Path
    stage1: dict
    identity: dict
    watched: dict
    archives: PilotInputs
    accepted: evidence.AcceptedGrid
    marker: dict
    flow_zip: Path


def _read_pinned(path: Path, pin: str, watched: dict) -> dict:
    watched[path] = file_state(path)
    value, _ = original.pinned_json(path, pin)
    return value


def _prepare(args, stage1_directory, stage1_landscape_sha256, selection_zip, selection_sha256, flow_zip) -> Inputs:
    archives, output, source, watched, accepted, marker, flow_zip = prior._original_inputs(
        args, selection_zip, selection_sha256, flow_zip,
    )
    directory = original.metadata_path(stage1_directory)
    registry.separate_output(output, [directory])
    sealed = _read_pinned(directory / prior.LANDSCAPE, stage1_landscape_sha256, watched)
    identity = prior._identity(args, source, selection_sha256, accepted)
    producer = sealed["identity"]["source"]
    equal(sealed["identity"], {**identity, "source": producer}, "joint_stage1_training_identity_changed")
    require(producer["consumer_git_tree"] == STAGE1_TREE
            and producer["consumer_runtime_source_sha256"] == STAGE1_RUNTIME
            and producer["consumer_runtime_versions"] == source["consumer_runtime_versions"],
            "joint_stage1_producer_mismatch")
    require(sealed["status"] == prior.FROZEN and sealed["scope"] == rate.SCOPE
            and sealed["independent_draws_generated"] is False and sealed["held_archive_opened"] is False,
            "joint_stage1_seal_required")
    equal(sealed["protocol"], rate.PROTOCOL, "joint_stage1_protocol_changed")
    parity = _read_pinned(directory / prior.GRID_PARITY, sealed["grid_parity_sha256"], watched)
    require(parity["effort_grid_arrays_exact"] is True
            and parity["shared_default_evaluator_parity"]["passed"] is True
            and parity["held_archive_opened"] is False
            and len(parity["historical_rate"]["reproduced_subsets"]) == 16,
            "joint_stage1_grid_parity_required")
    identity["solver_versions"] = {p: version(p) for p in ("casadi", "scipy")}
    identity["stage1_landscape_sha256"] = stage1_landscape_sha256
    return Inputs(output, directory, sealed, identity, watched, archives, accepted, marker, flow_zip)


def _bank(inputs: Inputs, seed: int, expected: dict):
    """Regenerate the Stage 1 bank from the pinned fold and six saved states."""
    start = time.perf_counter()
    training = evidence.training_fold(inputs.archives, inputs.accepted)
    inputs.watched.update(training.watched)
    family = evidence.frozen_family(inputs.flow_zip, inputs.accepted, inputs.marker,
                                    inputs.identity["original_experiment_sha256"])
    seconds = {}
    last = time.perf_counter()

    def checkpoint(arm, _values):
        nonlocal last
        now = time.perf_counter()
        seconds[arm] = now - last
        last = now

    draws = prior.sample_arms(training.pool, training.conditions, training.offsets, family, checkpoint, seed=seed)
    bank, exposure = prior._bank_with_windows(training, draws, seed)
    checkpoint("empirical_windows", bank["empirical_windows"])
    receipts = {arm: prior._draw_receipt(arm, values, seed) for arm, values in bank.items()}
    equal(receipts, expected, "joint_stage1_draw_bank_changed")
    timings = {"bank_and_inputs_seconds": time.perf_counter() - start, "sampling_seconds_by_arm": seconds}
    return bank, training, receipts, exposure, timings


def _evaluator_args(inputs: Inputs, bank, training):
    return bank, training.conditions[:, 0], training.contexts, prior._tracking_anchor(inputs.accepted)


def select(*, stage1_directory, stage1_landscape_sha256, selection_zip, selection_sha256, flow_zip=None, **args):
    """Replay the native rate slice and verify the joint gradients before search."""
    inputs = _prepare(args, stage1_directory, stage1_landscape_sha256, selection_zip, selection_sha256, flow_zip)
    output, sealed = inputs.output, inputs.stage1
    output.mkdir(mode=0o700, exist_ok=False)
    started = time.perf_counter()
    phase = "selection_bank"
    try:
        print("Regenerating the sealed Stage 1 selection bank and replaying its native rate search.", flush=True)
        bank, training, receipts, exposure, timings = _bank(inputs, joint.PROTOCOL["selection_seed"], sealed["sampling"])
        points = sealed["landscape"]
        phase = "stage1_original_search_replay"
        start = time.perf_counter()
        evaluator_args = _evaluator_args(inputs, bank, training)
        reproduced = rate.inspect_landscape(rate.frozen_evaluator(*evaluator_args))
        equal(reproduced, points, "joint_stage1_original_search_replay")
        evaluator = JointEvaluator(*evaluator_args)
        phase = "stage1_joint_slice"
        slice_report = joint.verify_stage1_slice(evaluator, points)
        write(output / SLICE, {"passed": True, "exact_native_search_replay": True, **slice_report,
                               "seconds": time.perf_counter() - start})
        phase = "gradient_verification"
        print("Stage 1 replay and joint slice passed. Checking objective and constraint gradients.", flush=True)
        anchors = joint.stage1_choices(points)
        gradients = joint.verify_gradients(evaluator, anchors)
        phase = "gradient_probe_native_parity"
        native = rate.native_config_evaluator(*evaluator_args)
        probes = (row["log2"] for row in gradients["checks"])
        gradients["native_rollout_parity"] = joint.verify_native_points(evaluator, native, probes)
        write(output / GRADIENT, gradients)
        phase = "joint_landscape_search"
        print("Gradients and native probe parity passed. Mapping the joint landscape.", flush=True)
        landscape = joint.search(evaluator, anchors)
        phase = "selected_native_parity"
        print("Checking all selected coordinates against the native rollout before sealing.", flush=True)
        selected = (row["selected_log2"] for row in landscape["choices"].values())
        write(output / NATIVE_PARITY, joint.verify_native_points(evaluator, native, selected))
        guarded._recheck(args, inputs.identity["source"], inputs.watched)
        report = {"status": FROZEN, "identity": inputs.identity, "protocol": joint.PROTOCOL, "scope": joint.SCOPE,
                  "stage1_slice_sha256": original.sha(output / SLICE),
                  "gradient_sha256": original.sha(output / GRADIENT),
                  "selected_native_parity_sha256": original.sha(output / NATIVE_PARITY),
                  "training_contexts": len(training.contexts), "training_frames": len(training.conditions),
                  "sampling": receipts, "empirical_window_replay": exposure, "held_archive_opened": False,
                  "independent_draws_generated": False, "landscape": landscape, **timings,
                  "seconds": time.perf_counter() - started}
        write(output / LANDSCAPE, report)
        return report
    except Exception as error:
        write(output / "selection_failure.private.json",
              {"phase": phase, "error_type": type(error).__name__, "message": str(error)})
        raise


def _evaluation_seals(inputs: Inputs, choice_sha256: str, stage1_evaluation_sha256: str) -> tuple[dict, dict]:
    sealed = _read_pinned(inputs.output / LANDSCAPE, choice_sha256, inputs.watched)
    equal(sealed["identity"], inputs.identity, "joint_selection_identity_changed")
    equal(sealed["protocol"], joint.PROTOCOL, "joint_selection_protocol_changed")
    equal(sealed["sampling"], inputs.stage1["sampling"], "joint_selection_bank_identity_changed")
    require(sealed["status"] == FROZEN and sealed["scope"] == joint.SCOPE
            and sealed["held_archive_opened"] is False and sealed["independent_draws_generated"] is False,
            "joint_sealed_selection_required")
    slice_proof = _read_pinned(inputs.output / SLICE, sealed["stage1_slice_sha256"], inputs.watched)
    gradients = _read_pinned(inputs.output / GRADIENT, sealed["gradient_sha256"], inputs.watched)
    require(slice_proof["passed"] is True and slice_proof["exact_native_search_replay"] is True
            and gradients["passed"] is True and gradients["native_rollout_parity"]["passed"] is True,
            "joint_presearch_checks_required")
    parity = _read_pinned(inputs.output / NATIVE_PARITY, sealed["selected_native_parity_sha256"], inputs.watched)
    checked = {tuple(row["log2"]) for row in parity["checks"] if row["feasible"] is True}
    chosen = {tuple(row["selected_log2"]) for row in sealed["landscape"]["choices"].values()}
    require(parity["passed"] is True and checked == chosen, "joint_selected_native_parity_required")
    # This file is first opened after the joint selection seal and its prerequisites pass.
    stage1 = _read_pinned(inputs.stage1_directory / prior.EVALUATION, stage1_evaluation_sha256, inputs.watched)
    equal(stage1["identity"], inputs.stage1["identity"], "joint_stage1_evaluation_identity_changed")
    require(stage1["status"] == prior.COMPLETE and stage1["choice_sha256"] == inputs.identity["stage1_landscape_sha256"]
            and stage1["scope"] == joint.SCOPE and stage1["held_archive_opened"] is False
            and stage1["uncertainty_unit"] == "monte_carlo_draw", "joint_stage1_independent_seal_required")
    return sealed, stage1


def _independent_replay(evaluator_args, stage1_landscape, stage1_evaluation, evaluator):
    comparisons = rate.evaluate_frozen(stage1_landscape, rate.frozen_evaluator(*evaluator_args))
    equal(comparisons, stage1_evaluation["comparisons"], "joint_stage1_independent_exact_replay")
    maximum_error = 0.
    for arm, row in comparisons.items():
        for label in ("grid", "continuous"):
            coordinate = (0., float(np.log2(row[label + "_weight"])) - rate.DEFAULT)
            point = evaluator(coordinate, arm=arm)
            actual = point.metrics(arm, joint.COUNTS[0])[:, 0]
            expected = row[label + "_metric_means"]
            require(point.nominal.feasible and np.allclose(actual, expected, rtol=joint.PARITY_RTOL, atol=joint.PARITY_ATOL),
                    "joint_independent_slice_score_changed")
            maximum_error = max(maximum_error, float(np.max(np.abs(actual - expected))))
    return maximum_error


def evaluate(*, choice_sha256, stage1_evaluation_sha256, stage1_directory, stage1_landscape_sha256,
             selection_zip, selection_sha256, flow_zip=None, **args):
    """Compare only frozen policies on exactly the Stage 1 independent bank."""
    inputs = _prepare(args, stage1_directory, stage1_landscape_sha256, selection_zip, selection_sha256, flow_zip)
    output = inputs.output
    if (output / EVALUATION).exists() or (output / EVALUATION).is_symlink():
        raise FileExistsError(output / EVALUATION)
    sealed, independent = _evaluation_seals(inputs, choice_sha256, stage1_evaluation_sha256)
    started = time.perf_counter()
    step = "evaluation_bank"
    try:
        seed = joint.PROTOCOL["evaluation_seed"]
        require(all(sealed["sampling"][arm]["seed"] == joint.PROTOCOL["selection_seed"] != seed
                    for arm in rate.ARMS), "joint_independent_seed_required")
        print("Regenerating the distinct Stage 1 evaluation bank after verifying the joint seal.", flush=True)
        bank, training, receipts, exposure, timings = _bank(inputs, seed, independent["sampling"])
        step = "stage1_independent_replay"
        evaluator_args = _evaluator_args(inputs, bank, training)
        evaluator = JointEvaluator(*evaluator_args)
        old = inputs.stage1["landscape"]
        replay_error = _independent_replay(evaluator_args, old, independent, evaluator)
        step = "compare_frozen_policies"
        comparisons = joint.score_frozen(evaluator, sealed["landscape"]["choices"], joint.stage1_choices(old))
        guarded._recheck(args, inputs.identity["source"], inputs.watched)
        report = {"status": COMPLETE, "identity": inputs.identity, "choice_sha256": choice_sha256,
                  "stage1_evaluation_sha256": stage1_evaluation_sha256, "scope": joint.SCOPE,
                  "uncertainty_unit": "monte_carlo_draw", "held_archive_opened": False,
                  "stage1_native_evaluation_exact_replay": True, "stage1_joint_slice_max_error": replay_error,
                  "sampling": receipts, "empirical_window_replay": exposure, "comparisons": comparisons,
                  **timings, "seconds": time.perf_counter() - started}
        write(output / EVALUATION, report)
        return report
    except Exception as error:
        failure_path = output / "evaluation_failure.private.json"
        if not (failure_path.exists() or failure_path.is_symlink()):
            write(failure_path, {"phase": step, "error_type": type(error).__name__, "message": str(error)})
        raise
