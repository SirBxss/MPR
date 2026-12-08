"""Reproduce the two sealed grids, inspect the rate axis and score frozen choices."""

import hashlib
import time

import numpy as np

from ..domain import a2_budget_pilot as pilot, a2_budget_study as study
from ..domain import a2_continuous_rate as policy, planner_parameter_selection as a2
from ..domain.artifact_registry import require
from ..io import a2_budget_pilot as reader, a2_continuous_rate as evidence
from ..io import artifact_registry as registry, development_experiment as original
from ..io.numeric_export_inputs import equal
from ..io.recording_ingestion import file_state
from ..modeling.matched_one_state_ar import OneStateAR
from . import a2_budget_pilot as prior, a2_budget_study as old_study
from .a2_heading_sensitivity import PR65_RUNTIME, PR65_TREE
from .locked_development_export import write
from .planner_parameter_selection import sample_arms

GRID_PARITY = "discrete_grid_parity.private.json"
LANDSCAPE = "rate_landscape.private.json"
EVALUATION = "independent_draw_evaluation.private.json"
FROZEN = "a2_continuous_rate_landscape_frozen"
STOPPED = "a2_continuous_rate_landscape_stopped"
COMPLETE = "a2_continuous_rate_independent_draw_evaluation_complete"
SHARED_DEFAULT_TOLERANCE = 1e-12


def _original_inputs(args, selection_zip, selection_sha256, flow_zip):
    inputs, output, source = prior._setup(args)
    project = original.metadata_path(args["project"])
    experiment = original.metadata_path(args["experiment"])
    selection_zip = original.metadata_path(selection_zip)
    watched = {selection_zip: file_state(selection_zip), experiment / "experiment.json": file_state(experiment / "experiment.json")}
    accepted = evidence.accepted_grid(selection_zip, selection_sha256)
    equal(source["consumer_runtime_versions"], accepted.runtime_versions, "continuous_rate_original_runtime")
    marker, _ = original.pinned_json(experiment / "experiment.json", args["experiment_sha256"])
    if flow_zip is None:
        folder = original.resolve(project, accepted.flow_experiment)
        flow_marker, _ = original.pinned_json(folder / "experiment.json", accepted.flow_experiment_sha256)
        request, _ = original.pinned_json(folder / "request.json", flow_marker["request_sha256"])
        flow_zip = original.resolve(project, request["result_zip"])
    flow_zip = original.metadata_path(flow_zip)
    watched[flow_zip] = file_state(flow_zip)
    registry.separate_output(output, [selection_zip, flow_zip])
    return inputs, output, source, watched, accepted, marker, flow_zip


def _draw_receipt(arm, draws, seed):
    return {"arm": arm, "seed": seed, "shape": list(draws.shape),
            "draw_array_sha256": hashlib.sha256(np.asarray(draws, dtype="<f8").tobytes()).hexdigest()}


def _replay_effort_grid(training, family, accepted):
    seed = policy.PROTOCOL["selection_seed"]
    draws = sample_arms(training.pool, training.conditions, training.offsets, family)
    for arm, values in draws.items():
        equal(_draw_receipt(arm, values, seed), accepted.draws[arm],
              "continuous_rate_original_draw_digest_" + arm)
    grid = a2.grid_costs(draws, training.conditions[:, 0], training.contexts)
    actual = a2.select_parameters(grid, [row["outing_id"] for row in training.contexts])
    equal(actual, accepted.selection, "continuous_rate_original_effort_grid_exact_parity")
    return draws


def _replay_rate_grid(args, directory, choices_sha256, exposure_receipt, exposure_sha256):
    """Regenerate the historical 16 subset selections from their original states."""
    directory = original.metadata_path(directory)
    inputs, output, source, exposure, watched = old_study._setup(args, exposure_receipt, exposure_sha256)
    registry.separate_output(output, [directory])
    path = directory / old_study.CHOICES
    frozen, _ = original.pinned_json(path, choices_sha256)
    old_source = frozen["source"]
    require(old_source["consumer_git_tree"] == PR65_TREE
            and old_source["consumer_runtime_source_sha256"] == PR65_RUNTIME
            and old_source["consumer_runtime_versions"] == source["consumer_runtime_versions"],
            "continuous_rate_historical_rate_source")
    records, _ = old_study._frozen_choices(
        directory, choices_sha256, old_source, exposure, exposure_sha256, watched,
    )
    # The helper returns the selected policies for audit. Selection replay scores the full grid.
    candidates = frozen["fixed_rate_candidate_indices"]
    require(len(records) == 16, "continuous_rate_historical_subset_count")
    require(all(row["choices"]["one_state_ar"]["status"] == "selected" for row in records),
            "continuous_rate_historical_requires_complete_ar_selections")
    panel, covariates = old_study._common_panel(inputs, exposure, watched)
    conditions, offsets = pilot.panel_layout(panel, covariates)
    labels = {}
    for spec in inputs.calibration:
        block, state = reader.open_accepted_outing(spec, labels=True)
        require(state == watched[spec.archive], "continuous_rate_historical_calibration_changed")
        labels[spec.outing_id] = block.y
    rows = []
    for subset in records:
        subset_index = subset["subset_index"]
        empirical = pilot.empirical_profiles(panel, {oid: labels[oid] for oid in subset["calibration_outing_ids"]})
        state_path = original.metadata_path(directory / "subsets.private" / f"{subset_index:02d}_ar_state.private.json")
        watched[state_path] = file_state(state_path)
        expected = subset["choices"]
        state, _ = original.pinned_json(state_path, expected["one_state_ar"]["fit_state_sha256"])
        legacy = state["state"]["legacy_model"]
        require(legacy["converged"] is True and legacy["training_frame_count"] == subset["calibration_frames"]
                and legacy["training_sequence_count"] == subset["calibration_sequences"],
                "continuous_rate_historical_ar_state")
        learned = OneStateAR.from_dict(state["state"]).sample(
            conditions, offsets, sample_count=pilot.DRAWS, seed=pilot.SEED,
        )
        choices = {}
        for arm, bank in zip(pilot.ARMS, (empirical, learned)):
            score = study.selection_score(bank, panel, conditions, offsets, candidates)
            equal(score, {key: expected[arm][key] for key in score},
                  f"continuous_rate_historical_grid_exact_parity_{subset_index}_{arm}")
            choices[arm] = [score["candidate"], score["prefix_candidate"]]
        rows.append({"subset_index": subset_index, "budget": subset["budget"], "64_and_32_candidate": choices})
    prior._recheck(args, source, watched)
    return {"choices_sha256": choices_sha256, "exposure_sha256": exposure_sha256,
            "grid_candidates": candidates, "reproduced_subsets": rows}


def _bank_with_windows(training, draws, seed):
    mask = np.empty((len(training.contexts), pilot.DRAWS), dtype=bool)
    windows = pilot.empirical_profiles(training.layout, training.labels, exact_replay=mask, seed=seed)
    bank = {**draws, "empirical_windows": windows}
    exposure = {
        "exact_query_draws": mask.sum(axis=1).tolist(),
        "only_exact_query_donor_contexts": sum(
            [start for strata in windows.values() for spans in strata for start in spans] == [query.start]
            and set(windows) == {query.outing}
            for query, windows in zip(training.layout.contexts, training.layout.donors)
        ),
    }
    return bank, exposure


def _tracking_anchor(accepted):
    row = accepted.selection["settings"]["draws_64_gate_0.20"]["nominal_diagnostics"]
    return row["grid_best_tracking_by_outing"]


def _shared_default_parity(point: policy.RatePoint, selection: dict) -> dict:
    """Check the common planner setting across the old and new evaluators."""
    setting = selection["settings"]["draws_64_gate_0.20"]["nominal_diagnostics"]
    expected_tracking = np.asarray(setting["nominal_tracking_by_outing"][a2.DEFAULT])
    expected_scores = np.asarray(selection["predicted_macro_metrics"])[a2.DEFAULT, :, :, :len(a2.COMPONENTS)]
    tracking = np.asarray(point.gate["nominal_tracking_by_outing"])
    scores = np.asarray([
        [point.draw_scores[arm][0, :count].mean(axis=0)
         for count in (policy.PROTOCOL["draws"], policy.PROTOCOL["prefix_draws"])]
        for arm in a2.ARMS
    ])
    errors = {}
    for name, actual, expected in (("nominal_tracking", tracking, expected_tracking),
                                    ("macro_components", scores, expected_scores)):
        require(actual.shape == expected.shape and np.allclose(
            actual, expected, rtol=SHARED_DEFAULT_TOLERANCE, atol=SHARED_DEFAULT_TOLERANCE,
        ), "continuous_rate_shared_default_" + name)
        errors[name + "_max_abs_error"] = float(np.max(np.abs(actual - expected)))
    return {"passed": True, "weight": a2.BASE.weight_curvature_rate,
            "absolute_and_relative_tolerance": SHARED_DEFAULT_TOLERANCE, **errors}


def _identity(args, source, selection_sha256, accepted):
    return {"source": source, "original_experiment_sha256": args["experiment_sha256"],
            "archive_set_sha256": args["archive_set_sha256"], "accepted_effort_grid_sha256": selection_sha256,
            "flow_result_sha256": accepted.flow_result_sha256,
            "fold": accepted.layout["fold"], "states": accepted.layout["saved_model_sha256"],
            "training_contexts_sha256": reader.value_sha256(accepted.layout["training_contexts"])}


def select(*, selection_zip, selection_sha256, flow_zip, study_directory, study_choices_sha256,
           exposure_receipt, exposure_sha256, **args):
    """Strict grid replay precedes the continuous comparison on the chosen fold."""
    require(study_directory is not None and study_choices_sha256 is not None
            and exposure_receipt is not None and exposure_sha256 is not None, "continuous_rate_historical_inputs")
    inputs, output, source, watched, accepted, marker, flow_zip = _original_inputs(
        args, selection_zip, selection_sha256, flow_zip,
    )
    registry.separate_output(output, [original.metadata_path(study_directory), original.metadata_path(exposure_receipt)])
    output.mkdir(mode=0o700, exist_ok=False)
    started = time.perf_counter()
    stage = "historical_rate_grid"
    try:
        print("Replaying the sealed rate grid on all 16 historical subsets.", flush=True)
        historical = _replay_rate_grid(args, study_directory, study_choices_sha256, exposure_receipt, exposure_sha256)
        require(all(index < len(policy.GRID) for index in historical["grid_candidates"]),
                "continuous_rate_historical_grid_outside_declared_bracket")
        stage = "original_effort_grid"
        print("Replaying the original effort grid and draw hashes on the first fold.", flush=True)
        family = evidence.frozen_family(flow_zip, accepted, marker, args["experiment_sha256"])
        training = evidence.training_fold(inputs, accepted)
        watched.update(training.watched)
        draws = _replay_effort_grid(training, family, accepted)
        stage = "shared_default_evaluator_parity"
        seed = policy.PROTOCOL["selection_seed"]
        bank, exposure = _bank_with_windows(training, draws, seed)
        evaluator = policy.frozen_evaluator(bank, training.conditions[:, 0], training.contexts, _tracking_anchor(accepted))
        shared_default = _shared_default_parity(evaluator(policy.DEFAULT), accepted.selection)
        identity = _identity(args, source, selection_sha256, accepted)
        prior._recheck(args, source, watched)
        write(output / GRID_PARITY, {
            **identity, "historical_rate": historical,
            "archived_effort_grid_decisions": accepted.selection["settings"],
            "effort_grid_arrays_exact": True, "effort_draw_hashes_exact": accepted.draws,
            "shared_default_evaluator_parity": shared_default,
            "held_archive_opened": False, "seconds": time.perf_counter() - started,
        })
        stage = "continuous_rate_landscape"
        print("Both grid replays and the shared evaluator check passed. Scanning the bounded rate landscape.", flush=True)
        landscape = policy.inspect_landscape(evaluator)
        parity = original.sha(output / GRID_PARITY)
        prior._recheck(args, source, watched)
        report = {"identity": identity, "protocol": policy.PROTOCOL, "grid_parity_sha256": parity, "scope": policy.SCOPE,
                  "training_contexts": len(training.contexts), "training_frames": len(training.conditions),
                  "empirical_window_replay": exposure, "held_archive_opened": False,
                  "independent_draws_generated": False,
                  "sampling": {arm: _draw_receipt(arm, values, seed) for arm, values in bank.items()},
                  "status": FROZEN if landscape["matched_grid_available"] else STOPPED,
                  "landscape": landscape, "seconds": time.perf_counter() - started}
        write(output / LANDSCAPE, report)
        return report
    except Exception as error:
        write(output / "selection_failure.private.json",
              {"stage": stage, "error_type": type(error).__name__, "message": str(error)})
        raise


def evaluate(*, choice_sha256, selection_zip, selection_sha256, flow_zip, **args):
    """Generate an independent bank after validating the external choice seal."""
    inputs, output, source, watched, accepted, marker, flow_zip = _original_inputs(
        args, selection_zip, selection_sha256, flow_zip,
    )
    landscape_path = original.metadata_path(output / LANDSCAPE)
    parity_path = original.metadata_path(output / GRID_PARITY)
    watched.update({path: file_state(path) for path in (landscape_path, parity_path)})
    sealed, _ = original.pinned_json(landscape_path, choice_sha256)
    identity = _identity(args, source, selection_sha256, accepted)
    require(sealed["status"] == FROZEN and sealed["identity"] == identity
            and sealed["scope"] == policy.SCOPE
            and sealed["independent_draws_generated"] is False
            and sealed["held_archive_opened"] is False, "continuous_rate_sealed_selection_required")
    equal(sealed["protocol"], policy.PROTOCOL, "continuous_rate_sealed_protocol")
    parity, _ = original.pinned_json(parity_path, sealed["grid_parity_sha256"])
    require(parity["effort_grid_arrays_exact"] is True
            and parity["shared_default_evaluator_parity"]["passed"] is True
            and len(parity["historical_rate"]["reproduced_subsets"]) == 16,
            "continuous_rate_sealed_parity_required")
    if (output / EVALUATION).exists() or (output / EVALUATION).is_symlink():
        raise FileExistsError(output / EVALUATION)
    started = time.perf_counter()
    seed = policy.EVALUATION_SEED
    require(all(sealed["sampling"][arm]["seed"] == policy.PROTOCOL["selection_seed"] != seed
                for arm in policy.ARMS), "continuous_rate_independent_seed_required")
    print("Scoring frozen policies on the independent training-context draw bank.", flush=True)
    family = evidence.frozen_family(flow_zip, accepted, marker, args["experiment_sha256"])
    training = evidence.training_fold(inputs, accepted)
    watched.update(training.watched)
    draws = sample_arms(training.pool, training.conditions, training.offsets, family, seed=seed)
    bank, exposure = _bank_with_windows(training, draws, seed)
    receipts = {arm: _draw_receipt(arm, values, seed) for arm, values in bank.items()}
    evaluator = policy.frozen_evaluator(bank, training.conditions[:, 0], training.contexts, _tracking_anchor(accepted))
    comparisons = policy.evaluate_frozen(sealed["landscape"], evaluator)
    prior._recheck(args, source, watched)
    report = {"status": COMPLETE, "identity": identity, "choice_sha256": choice_sha256,
              "scope": policy.SCOPE, "uncertainty_unit": "monte_carlo_draw",
              "held_archive_opened": False, "sampling": receipts, "empirical_window_replay": exposure,
              "comparisons": comparisons, "seconds": time.perf_counter() - started}
    write(output / EVALUATION, report)
    return report
