"""Read the accepted training fold and its frozen laws without opening its held archive."""

from dataclasses import dataclass
import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from ..domain import a2_budget_pilot as pilot, planner_parameter_selection as a2
from ..domain.artifact_registry import require
from ..modeling.matched_flow import MatchedFlow, MODES
from ..modeling.matched_gaussian import MatchedGaussian
from . import a2_budget_pilot as reader, artifact_registry as registry
from . import development_experiment as original
from .numeric_export_inputs import equal
from .planner_parameter_selection import FrozenFamily
from .recording_ingestion import file_state
from .spatial_planner_pilot import _pinned_bytes
from .temporal_planner_pilot import restore_models


@dataclass(frozen=True)
class AcceptedGrid:
    flow_experiment: str
    flow_experiment_sha256: str
    flow_result_sha256: str
    layout: dict
    runtime_versions: dict
    selection: dict
    draws: dict


def accepted_grid(path: Path, pin: str) -> AcceptedGrid:
    """Read selection-only members from the externally pinned a2 result."""
    with ZipFile(BytesIO(_pinned_bytes(path, pin))) as archive:
        def read(name):
            return registry.decode(archive.read("parameter_selection/" + name))

        manifest = read("selection_manifest.private.json")
        report = read("design_report.private.json")
        frozen = read("choices_frozen.private.json")
        equal(manifest["protocol"], a2.PROTOCOL, "continuous_rate_accepted_grid_protocol")
        require(manifest["revision"] == report["revision"] == a2.REVISION
                and report["status"] == "complete_parameter_selection_design_ready"
                and report["held_scoring_performed"] is False and report["model_sampling_performed"] is False
                and report["manifest_sha256"] == reader.value_sha256(manifest)
                and len(manifest["folds"]) == 7 and report["fold_evidence"] == manifest["folds"],
                "continuous_rate_accepted_grid_lineage")
        layout = manifest["folds"][0]
        held = layout["fold"]["validation_outing"]
        name = held + "_selection.private.json"
        selection = read(name)
        require(frozen["held_scoring_started"] is False
                and frozen["selection_file_sha256"][held] == reader.value_sha256(selection),
                "continuous_rate_original_choices_seal")
        draws = {arm: read(held + "_sampling_" + arm + ".private.json") for arm in a2.ARMS}
    return AcceptedGrid(
        manifest["flow_experiment_directory"], manifest["flow_experiment_sha256"], manifest["flow_result_sha256"],
        layout, report["source"]["consumer_runtime_versions"], selection, draws,
    )


def frozen_family(path: Path, accepted: AcceptedGrid, marker: dict, original_pin: str) -> FrozenFamily:
    """Restore the selected six model states against their accepted grid hashes."""
    fold = accepted.layout["fold"]
    raw = _pinned_bytes(path, accepted.flow_result_sha256)
    with ZipFile(BytesIO(raw)) as archive:
        experiment_raw = archive.read("experiment/experiment.json")
        experiment = registry.decode(experiment_raw)
        require(hashlib.sha256(experiment_raw).hexdigest() == accepted.flow_experiment_sha256
                and experiment["original_gaussian_experiment_sha256"] == original_pin
                and experiment["folds"] == marker["folds"] and fold == marker["folds"][0],
                "continuous_rate_frozen_flow_ancestry")
        one_raw = archive.read("training/accepted_one_state_ar_result.zip")
        require(hashlib.sha256(one_raw).hexdigest() == experiment["one_state_ar_result_sha256"],
                "continuous_rate_frozen_one_state_ancestry")
        with ZipFile(BytesIO(one_raw)) as one:
            one_marker = registry.decode(one.read("experiment/experiment.json"))
            stationary_raw = one.read("training/accepted_stationary_ar_result.zip")
        require(hashlib.sha256(stationary_raw).hexdigest() == one_marker["stationary_ar_result_sha256"],
                "continuous_rate_frozen_stationary_ancestry")
        with ZipFile(BytesIO(stationary_raw)) as stationary:
            stationary_marker = registry.decode(stationary.read("experiment/experiment.json"))
            gaussian_raw = stationary.read("training/accepted_gaussian_result.zip")
        require(hashlib.sha256(gaussian_raw).hexdigest() == stationary_marker["gaussian_result_sha256"],
                "continuous_rate_frozen_gaussian_ancestry")
        selected = {}
        with ZipFile(BytesIO(gaussian_raw)) as gaussian:
            require(registry.decode(gaussian.read("experiment/experiment.json")) == marker,
                    "continuous_rate_frozen_gaussian_original_experiment")
            for mode in original.MODEL_NAMES:
                saved_raw = gaussian.read(f"training/{fold['fold_id']}_{mode}_model.json")
                saved = registry.decode(saved_raw)
                state = MatchedGaussian.from_dict(saved["state"])
                require(saved["fold"] == fold and saved["experiment_sha256"] == original_pin and state.mode == mode,
                        "continuous_rate_frozen_gaussian_fold")
                selected[mode] = (state, hashlib.sha256(saved_raw).hexdigest())
        conditional, conditional_pin = selected["conditional_gaussian"]
        unconditional, unconditional_pin = selected["unconditional_gaussian"]
        temporal = restore_models(one_raw, stationary_raw, fold, conditional, conditional_pin)
        hashes = {"unconditional_gaussian": unconditional_pin, **temporal.hashes}
        flows = {}
        for mode in MODES:
            stem = "training/" + fold["fold_id"] + "_" + mode
            model_raw, calibration_raw = (archive.read(stem + suffix)
                                          for suffix in ("_model.json", "_calibration.json"))
            model, calibration = map(registry.decode, (model_raw, calibration_raw))
            state = MatchedFlow.from_dict(model["state"])
            require(model["fold"] == fold and model["experiment_sha256"] == accepted.flow_experiment_sha256
                    and model["base_conditional_transform_source_sha256"] == conditional_pin
                    and calibration["passed"] is True and calibration["solver"] == a2.PROTOCOL["flow_solver"]
                    and calibration["selected_steps"] == a2.PROTOCOL["flow_steps"]
                    and state.mode == mode and state.training_rows == conditional.training_rows,
                    "continuous_rate_frozen_flow_state")
            flows[mode] = state
            hashes[mode + "_flow"] = hashlib.sha256(model_raw).hexdigest()
            hashes[mode + "_flow_solver"] = hashlib.sha256(calibration_raw).hexdigest()
    require(hashes == accepted.layout["saved_model_sha256"]
            and unconditional.training_rows == conditional.training_rows == accepted.layout["training_pool_rows"],
            "continuous_rate_accepted_model_pins")
    return FrozenFamily(unconditional, temporal, flows, hashes)


@dataclass(frozen=True)
class TrainingFold:
    contexts: list[dict]
    layout: pilot.Panel
    conditions: np.ndarray
    offsets: np.ndarray
    labels: dict[str, np.ndarray]
    watched: dict

    @property
    def pool(self) -> np.ndarray:
        return np.concatenate(list(self.labels.values()))


def training_fold(inputs: reader.PilotInputs, accepted: AcceptedGrid) -> TrainingFold:
    """Use exactly the original first fold's six training outing objects."""
    specs = (*inputs.calibration, inputs.audit_outing)
    fold = accepted.layout["fold"]
    require(fold["validation_outing"] == inputs.outer_held
            and fold["training_outings"] == [spec.outing_id for spec in specs],
            "continuous_rate_frozen_training_roles")
    watched, covariates, eligible = {}, {}, {}
    for spec in specs:
        values, watched[spec.archive] = reader.open_accepted_outing(spec, labels=False)
        covariates[spec.outing_id] = values
        eligible[spec.outing_id] = pilot.eligible_sequences(
            spec.outing_id, spec.rows["estimate_source_time_ns_decimal"], spec.offsets, values[:, 0],
        )
    records = {spec.outing_id: [
        {**seq.record(), "status": "eligible", "source_start_ns_decimal":
         str(int(spec.rows["estimate_source_time_ns_decimal"][seq.start]))} for seq in eligible[spec.outing_id]
    ] for spec in specs}
    contexts = a2.context_descriptors(records, fold["training_outings"])
    require(contexts == accepted.layout["training_contexts"]
            and contexts[-1]["stop_row"] == accepted.layout["selection_frame_count"],
            "continuous_rate_original_context_parity")
    sequences = tuple(seq for available in eligible.values()
                      for seq in pilot.spread(available, a2.CONTEXTS_PER_OUTING))
    require([(seq.outing, seq.index, seq.start, seq.stop) for seq in sequences] ==
            [(row["outing_id"], row["original_sequence_index"], row["original_start_row"], row["original_stop_row"])
             for row in contexts], "continuous_rate_window_panel_identity")
    windows = []
    for query in sequences:
        options = {oid: pilot.donor_windows(query, donors) for oid, donors in eligible.items()}
        windows.append({oid: donors for oid, donors in options.items() if donors})
    require(all(windows), "continuous_rate_empirical_window_support")
    panel = pilot.Panel(sequences, tuple(windows), {})
    conditions, offsets = pilot.panel_layout(panel, covariates)
    require(offsets.tolist() == [0] + [row["stop_row"] for row in contexts],
            "continuous_rate_original_sequence_resets")
    labels = {}
    for spec in specs:
        block, state = reader.open_accepted_outing(spec, labels=True)
        require(state == watched[spec.archive] == file_state(spec.archive),
                "continuous_rate_training_outing_changed")
        labels[spec.outing_id] = block.y
    require(sum(len(y) for y in labels.values()) == accepted.layout["training_pool_rows"],
            "continuous_rate_training_pool_size")
    return TrainingFold(contexts, panel, conditions, offsets, labels, watched)
