"""Seal fixed-controller forecasts and score them against an existing development audit."""

from pathlib import Path
from statistics import mean

import numpy as np

from ..domain import a2_budget_pilot as pilot, a2_budget_study as study, a2_rate_design as rate
from ..domain import planner_parameter_selection as a2
from ..domain.artifact_registry import require
from ..io import a2_budget_pilot as reader, artifact_registry as registry, development_experiment as original
from ..io.numeric_export_inputs import equal as equal_json
from ..io.recording_ingestion import file_state
from ..modeling.matched_one_state_ar import MAX_SAMPLED_PADDED_FRAMES, OneStateAR
from . import a2_budget_pilot as prior, a2_budget_study as repeated
from .a2_heading_sensitivity import PR65_RUNTIME, PR65_TREE
from .locked_development_export import write
from .spatial_planner_benchmark import _crps


REVISION = "a2-matched-paired-forecast-v1"
FORECASTS = "forecasts.private.json"
SCORES = "scores.private.json"
FROZEN = "a2_paired_forecasts_frozen"
STOPPED = "a2_paired_forecast_no_common_support"
COMPLETE = "a2_paired_forecast_development_comparison_complete"
TOL = 1e-10
PROTOCOL = {
    "scope": "previously_consulted_development_audit",
    "controller": "common_frozen_full_budget_choice",
    "methods": list(pilot.ARMS), "calibration_outings": pilot.BUDGETS[-1],
    "draws": pilot.DRAWS, "prefix_draws": pilot.PREFIX, "seed": pilot.SEED,
    "loss_components": list(a2.COMPONENTS), "cadence_tolerance_ns": pilot.CADENCE_NS,
    "audit_observation": "previous_sequence_total_minus_same_sequence_nominal",
    "support": "audit_contexts_with_intact_calibration_donor_windows",
    "primary": "equal_sequence_mean_crps_for_paired_loss",
    "dependence_unit": "one_development_outing",
}


def _read(path: Path, pin: str, watched: dict) -> dict:
    path = original.metadata_path(path)
    watched[path] = file_state(path)
    return original.pinned_json(path, pin)[0]


def _setup(args: dict, study_directory: Path, choices_sha256: str, exposure_receipt: Path, exposure_sha256: str):
    inputs, output, source, exposed, watched = repeated._setup(args, exposure_receipt, exposure_sha256)
    directory = original.metadata_path(study_directory)
    registry.separate_output(output, [directory])
    record = _read(directory / repeated.CHOICES, choices_sha256, watched)
    predecessor = record["source"]
    require(predecessor["consumer_git_tree"] == PR65_TREE
            and predecessor["consumer_runtime_source_sha256"] == PR65_RUNTIME,
            "paired_forecast_reviewed_selection_source_required")
    equal_json(predecessor["consumer_runtime_versions"], source["consumer_runtime_versions"],
               "paired_forecast_runtime_versions")
    rows, _ = repeated._frozen_choices(directory, choices_sha256, predecessor, exposed, exposure_sha256, watched)
    require(np.array_equal(a2.TASKS.mean(axis=0), np.zeros(3)), "paired_forecast_zero_mean_nominal_tasks_required")
    full, = [row for row in rows if row["budget"] == pilot.BUDGETS[-1]]
    choices = full["choices"]
    candidate = choices["empirical"]["candidate"]
    require(choices["one_state_ar"]["status"] == "selected" and choices["one_state_ar"]["native_converged"] is True
            and all(method["candidate"] == method["prefix_candidate"] == candidate for method in choices.values())
            and full["calibration_outing_ids"] == [spec.outing_id for spec in inputs.calibration],
            "paired_forecast_shared_full_budget_controller_required")
    ar_state = directory / "subsets.private" / f"{full['subset_index']:02d}_ar_state.private.json"
    plan = {
        "revision": REVISION, "protocol": PROTOCOL, "source": source, "selection_source": predecessor,
        "choices_sha256": choices_sha256, "exposure_sha256": exposure_sha256,
        "experiment_sha256": inputs.experiment_sha256, "accepted_archive_set_sha256": inputs.archive_set_sha256,
        "target": exposed["development_evaluation_target"], "controller_candidate": candidate,
        "rate_weight": study.CONFIGS[candidate].weight_curvature_rate,
        "calibration_outing_ids": full["calibration_outing_ids"],
        "calibration_frames": full["calibration_frames"], "calibration_sequences": full["calibration_sequences"],
        "ar_state_sha256": choices["one_state_ar"]["fit_state_sha256"],
    }
    return inputs, output, directory, plan, ar_state, watched


def _audit_panel(inputs: reader.PilotInputs, target: dict, watched: dict) -> tuple[pilot.Panel, np.ndarray]:
    eligible = {}
    for spec in inputs.calibration:
        values, watched[spec.archive] = reader.open_accepted_outing(spec, labels=False)
        eligible[spec.outing_id] = prior._sequence_metadata(spec, values)
    spec = inputs.audit_outing
    covariates, watched[spec.archive] = reader.open_accepted_outing(spec, labels=False)
    by_index = {sequence.index: sequence for sequence in prior._sequence_metadata(spec, covariates)}
    indices = [row["sequence_index"] for row in target["contexts"]]
    require(indices == sorted(set(indices)) and all(index in by_index for index in indices),
            "paired_forecast_audit_sequence_support")
    sequences = [by_index[index] for index in indices]
    equal_json([sequence.record() for sequence in sequences], target["contexts"],
               "paired_forecast_audit_context_parity")

    contexts, donors, coverage = [], [], []
    for sequence in sequences:
        windows = {key: pilot.donor_windows(sequence, bank) for key, bank in eligible.items()}
        windows = {key: starts for key, starts in windows.items() if starts}
        coverage.append({
            "sequence_index": sequence.index,
            "donor_outings": len(windows), "donor_sequences": sum(map(len, windows.values())),
            "donor_windows": sum(len(starts) for groups in windows.values() for starts in groups),
        })
        if windows:
            contexts.append(sequence)
            donors.append(windows)
    return pilot.Panel(tuple(contexts), tuple(donors), {"coverage": coverage}), covariates


def _increments(profiles: np.ndarray, conditions: np.ndarray, offsets: np.ndarray,
                panel: pilot.Panel, candidate: int) -> list[dict]:
    require(profiles.shape == (pilot.DRAWS, len(conditions), 21) and np.isfinite(profiles).all(),
            "paired_forecast_profile_shape")
    result = []
    for i, sequence in enumerate(panel.contexts):
        lo, hi = offsets[i:i + 2]
        outputs = a2.rollout_costs_for_config(profiles[:, lo:hi], conditions[lo:hi, 0], sequence.intervals(),
                                              study.CONFIGS[candidate], np.zeros((1, 3)))
        result.append({key: outputs[key][:, 0].tolist() for key in a2.COMPONENTS})
    return result


def forecast(*, study_directory: Path, choices_sha256: str, exposure_receipt: Path, exposure_sha256: str,
             **args) -> dict:
    """Use audit covariates and calibration labels to freeze complete matched forecasts."""
    inputs, output, _, plan, state_path, watched = _setup(
        args, study_directory, choices_sha256, exposure_receipt, exposure_sha256,
    )
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    panel, covariates = _audit_panel(inputs, plan["target"], watched)
    report = {
        "plan": plan, **panel.support, "contexts": [],
        "status": FROZEN if panel.contexts else STOPPED,
        "prior_audit_receipt_opened": False, "audit_residuals_decoded": False,
        "outer_held_numeric_opened": False,
    }
    prior._recheck(args, plan["source"], watched)
    output.mkdir(mode=0o700, exist_ok=False)
    if panel.contexts:
        require(pilot.DRAWS * len(panel.contexts) * max(seq.length for seq in panel.contexts)
                <= MAX_SAMPLED_PADDED_FRAMES, "paired_forecast_sample_bound")
        state = _read(state_path, plan["ar_state_sha256"], watched)
        model = OneStateAR.from_dict(state["state"])
        legacy = state["state"]["legacy_model"]
        require(legacy["converged"] is True and legacy["training_frame_count"] == plan["calibration_frames"]
                and legacy["training_sequence_count"] == plan["calibration_sequences"], "paired_forecast_ar_fit_lineage")

        training = {}
        for spec in inputs.calibration:
            block, identity = reader.open_accepted_outing(spec, labels=True)
            require(identity == watched[spec.archive], "paired_forecast_calibration_archive_changed")
            training[spec.outing_id] = block.y
        conditions, offsets = pilot.panel_layout(panel, {inputs.audit: covariates})
        candidate = plan["controller_candidate"]
        empirical = _increments(pilot.empirical_profiles(panel, training), conditions, offsets, panel, candidate)
        ar = _increments(model.sample(conditions, offsets, sample_count=pilot.DRAWS, seed=pilot.SEED),
                         conditions, offsets, panel, candidate)
        for seq, emp, learned in zip(panel.contexts, empirical, ar):
            nominal, _, _ = rate.nominal_summary(covariates[seq.start:seq.stop, 0], seq.intervals(), study.CONFIGS[candidate])
            report["contexts"].append({
                "sequence": seq.record(), "nominal": dict(zip(a2.COMPONENTS, nominal.tolist())),
                "draws": {"empirical": emp, "one_state_ar": learned},
            })
    prior._recheck(args, plan["source"], watched)
    write(output / FORECASTS, report)
    return report


def _components(values: dict, count: int | None = None) -> np.ndarray:
    array = np.asarray([values[key] for key in a2.COMPONENTS], dtype=float)
    expected = (len(a2.COMPONENTS),) if count is None else (len(a2.COMPONENTS), count)
    require(array.shape == expected and np.isfinite(array).all() and (array >= 0).all()
            and np.allclose(array[-1], array[:-1].sum(axis=0), rtol=TOL, atol=TOL),
            "paired_forecast_invalid_components")
    return array


def _validated_contexts(sealed: dict, target: dict):
    coverage = sealed["coverage"]
    require([row["sequence_index"] for row in coverage] == [seq["sequence_index"] for seq in target["contexts"]]
            and all(0 <= row["donor_outings"] <= row["donor_sequences"] <= row["donor_windows"]
                    and bool(row["donor_outings"]) == bool(row["donor_windows"]) for row in coverage),
            "paired_forecast_sealed_coverage")
    expected = [seq for seq, row in zip(target["contexts"], coverage) if row["donor_windows"]]
    contexts = sealed["contexts"]
    equal_json([row["sequence"] for row in contexts], expected, "paired_forecast_sealed_context_identity")
    require(bool(contexts), "paired_forecast_supported_contexts_required")
    for row in contexts:
        require(set(row["draws"]) == set(pilot.ARMS), "paired_forecast_both_draw_sets_required")
        yield (row["sequence"], _components(row["nominal"]),
               {method: _components(values, pilot.DRAWS) for method, values in row["draws"].items()})


def _paired_observation(total: np.ndarray, nominal: np.ndarray) -> np.ndarray:
    delta = total - nominal
    require(np.all(delta >= -TOL * np.maximum(1., np.maximum(total, nominal))),
            "paired_forecast_negative_paired_observation")
    delta = np.maximum(delta, 0.)
    require(np.isclose(delta[-1], delta[:-1].sum(), rtol=TOL, atol=TOL * max(1., total[-1], nominal[-1])),
            "paired_forecast_paired_observation_sum")
    delta[-1] = delta[:-1].sum()
    return delta


def _score_context(observed: np.ndarray, draws: np.ndarray) -> dict:
    result = {}
    for count in (pilot.DRAWS, pilot.PREFIX):
        ensemble = draws[:, :count]
        result[str(count)] = {
            component: {"forecast_mean": float(samples.mean()),
                        "crps": _crps(samples, np.array([target]))}
            for component, samples, target in zip(a2.COMPONENTS, ensemble, observed)
        }
    return result


def _summaries(rows: list[dict]) -> dict:
    result = {}
    for count in (str(pilot.DRAWS), str(pilot.PREFIX)):
        by_method = {}
        for method in pilot.ARMS:
            by_method[method] = {}
            for key in a2.COMPONENTS:
                predictions = [row["methods"][method][count][key] for row in rows]
                observed = [row["paired_observed"][key] for row in rows]
                errors = [prediction["forecast_mean"] - value for prediction, value in zip(predictions, observed)]
                by_method[method][key] = {
                    "forecast_mean": mean(item["forecast_mean"] for item in predictions),
                    "observed_mean": mean(observed), "mean_bias": mean(errors),
                    "mae_of_forecast_mean": mean(map(abs, errors)), "crps": mean(item["crps"] for item in predictions),
                }
        result[count] = {"methods": by_method, "ar_minus_empirical_crps": {
            key: by_method["one_state_ar"][key]["crps"] - by_method["empirical"][key]["crps"] for key in a2.COMPONENTS
        }}
    return result


def score(*, study_directory: Path, choices_sha256: str, exposure_receipt: Path, exposure_sha256: str,
          forecasts_sha256: str, prior_audit_sha256: str, **args) -> dict:
    """Open the prior audit receipt after checking the forecast seal and scope."""
    _, output, directory, plan, _, watched = _setup(args, study_directory, choices_sha256, exposure_receipt, exposure_sha256)
    score_path = output / SCORES
    if score_path.exists() or score_path.is_symlink():
        raise FileExistsError(score_path)
    sealed = _read(output / FORECASTS, forecasts_sha256, watched)
    require(sealed["status"] == FROZEN and all(sealed[key] is False for key in (
            "prior_audit_receipt_opened", "audit_residuals_decoded", "outer_held_numeric_opened")),
            "paired_forecast_sealed_predictions_required")
    equal_json(sealed["plan"], plan, "paired_forecast_sealed_plan_parity")
    contexts = list(_validated_contexts(sealed, plan["target"]))
    prior._recheck(args, plan["source"], watched)

    audit = _read(directory / repeated.AUDIT, prior_audit_sha256, watched)
    require(audit["status"] in (repeated.COMPLETE, repeated.PARTIAL) and audit["revision"] == study.REVISION
            and audit["choices_sha256"] == choices_sha256 and audit["exposure_sha256"] == exposure_sha256
            and audit["outer_held_numeric_opened"] is False, "paired_forecast_prior_audit_lineage")
    equal_json(audit["protocol"], study.PROTOCOL, "paired_forecast_prior_audit_protocol")
    equal_json(audit["source"], plan["selection_source"], "paired_forecast_prior_audit_source")
    equal_json(audit["audit_target"], plan["target"], "paired_forecast_prior_audit_target")
    grid = audit["audit_candidates"][str(plan["controller_candidate"])]
    observed = grid["sequence_scores"]
    require([row["sequence_index"] for row in observed] == [seq["sequence_index"] for seq in plan["target"]["contexts"]],
            "paired_forecast_prior_audit_sequence_order")
    values = {row["sequence_index"]: _components(row["metrics"]) for row in observed}
    require(np.allclose(np.array(list(values.values())).mean(axis=0), _components(grid["observed"]), rtol=TOL, atol=TOL),
            "paired_forecast_prior_audit_mean_parity")
    rows = []
    for sequence, nominal, methods in contexts:
        actual = _paired_observation(values[sequence["sequence_index"]], nominal)
        rows.append({"sequence": sequence, "paired_observed": dict(zip(a2.COMPONENTS, actual.tolist())),
                     "methods": {name: _score_context(actual, draws) for name, draws in methods.items()}})
    report = {
        "status": COMPLETE, "plan": plan, "forecasts_sha256": forecasts_sha256, "prior_audit_sha256": prior_audit_sha256,
        "matched_sequences": len(rows), "matched_frames": sum(row["sequence"]["frame_count"] for row in rows),
        "scores": _summaries(rows), "contexts": rows, "coverage": sealed["coverage"],
        "audit_residuals_decoded": False, "outer_held_numeric_opened": False,
    }
    prior._recheck(args, plan["source"], watched)
    write(score_path, report)
    return report
