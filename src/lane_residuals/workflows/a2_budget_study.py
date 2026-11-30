"""Run calibration selection and a separately sealed a2 development audit."""

from pathlib import Path
import time

import numpy as np

from ..domain import a2_budget_pilot as pilot, a2_budget_study as study, a2_replay_exposure as exposure
from ..domain import a2_repeated_budget as support, planner_parameter_selection as a2
from ..domain.artifact_registry import require
from ..io import a2_budget_pilot as reader, artifact_registry as registry, development_experiment as original
from ..io.numeric_export_inputs import equal as equal_json
from ..io.recording_ingestion import file_state
from . import a2_budget_pilot as prior, a2_replay_exposure as exposure_workflow
from .locked_development_export import write

PR64_TREE = "350ba1fc34997099bb9a16587f72cdc9baa4ae95"
PR64_RUNTIME = "4f9c94068388ef90a58ad270aca3ef673c11496da16de5b3c3b50bd95902b3ac"
PLAN = "selection_plan.private.json"
CHOICES = "choices_frozen.private.json"
AUDIT = "audit.private.json"
FROZEN = "a2_repeated_budget_choices_frozen"
COMPLETE = "a2_repeated_budget_development_audit_complete"
PARTIAL = "a2_repeated_budget_development_audit_partial_fits"


def _setup(args: dict, exposure_receipt: Path, exposure_sha256: str):
    path = original.metadata_path(exposure_receipt)
    watched = {path: file_state(path)}
    sealed, _ = original.pinned_json(path, exposure_sha256)
    previous = sealed["source"]
    require(sealed["status"] == exposure_workflow.READY and sealed["revision"] == exposure.REVISION
            and not sealed["stop_reasons"] and previous["consumer_git_tree"] == PR64_TREE
            and previous["consumer_runtime_source_sha256"] == PR64_RUNTIME
            and all(sealed[key] is False for key in (
                "residual_arrays_decoded", "model_fit_attempted", "sampling_attempted",
                "outer_held_numeric_opened", "inner_audit_numeric_opened", "calibration_budget_selection_authorized")),
            "budget_study_reviewed_ready_exposure_required")
    equal_json(sealed["protocol"], exposure.PROTOCOL, "budget_study_exposure_protocol")
    inputs, output, source = prior._setup(args)
    registry.separate_output(output, [path.parent])
    require(inputs.experiment_sha256 == sealed["experiment_sha256"]
            and inputs.archive_set_sha256 == sealed["accepted_archive_set_sha256"],
            "budget_study_exposure_archive_identity")
    equal_json(previous["consumer_runtime_versions"], source["consumer_runtime_versions"],
               "budget_study_exposure_runtime_versions")
    candidates = sealed["fixed_rate_candidate_indices"]
    require(type(candidates) is list and len(candidates) >= 2
            and all(type(c) is int and 0 <= c < len(study.CONFIGS) for c in candidates)
            and candidates == sorted(set(candidates)), "budget_study_rate_grid")
    target = sealed["development_evaluation_target"]
    spec = inputs.audit_outing
    contexts = target["contexts"]
    require(target["scope"] == "previously_consulted_inner_development_audit"
            and target["outing_id"] == spec.outing_id == inputs.audit
            and target["numeric_sha256"] == spec.numeric_sha256 and target["archive_sha256"] == spec.archive_sha256
            and target["disjoint_from_every_calibration_subset"] is True
            and inputs.audit != inputs.outer_held
            and all(spec.outing_id != item.outing_id and spec.numeric_sha256 != item.numeric_sha256
                    and spec.archive_sha256 != item.archive_sha256 for item in inputs.calibration)
            and all(inputs.audit not in row["calibration_outing_ids"] for row in sealed["subset_exposure"])
            and len(contexts) == target["sequence_count"] == a2.CONTEXTS_PER_OUTING
            and sum(row["frame_count"] for row in contexts) == target["frame_count"]
            and reader.value_sha256(contexts) == target["contexts_sha256"], "budget_study_audit_target_identity")
    return inputs, output, source, sealed, watched


def _common_panel(inputs: reader.PilotInputs, sealed: dict, watched: dict):
    """Rebuild covariate support and compare its exact donor geometry before label access."""
    covariates, eligible = {}, {}
    for spec in inputs.calibration:
        values, watched[spec.archive] = reader.open_accepted_outing(spec, labels=False)
        covariates[spec.outing_id] = values
        eligible[spec.outing_id] = prior._sequence_metadata(spec, values)
    parent = pilot.build_panel(eligible)
    panel, findings = support.support_panel(parent, {spec.outing_id: spec.offsets for spec in inputs.calibration})
    coverage = {key: findings[key] for key in (
        "parent_context_count", "common_context_count", "common_contexts_by_outing",
        "parent_frame_length_histograms_by_outing", "common_frame_length_histograms_by_outing")}
    require(not findings["reasons"] and min(coverage["common_contexts_by_outing"].values())
            >= exposure.PROTOCOL["minimum_common_contexts_per_outing"], "budget_study_common_support")
    equal_json(coverage, sealed["coverage"], "budget_study_coverage_parity")
    equal_json(findings["common_contexts"], sealed["common_contexts"], "budget_study_context_parity")
    digest = reader.value_sha256([{"sequence": row.record(), "donor_starts": starts}
                                  for row, starts in zip(panel.contexts, panel.donors)])
    require(digest == sealed["common_panel_sha256"], "budget_study_panel_digest")
    equal_json(exposure.exposure(panel, findings["subsets"]), sealed["subset_exposure"],
               "budget_study_subset_exposure_parity")
    return panel, covariates


def _fit_score(blocks, panel: pilot.Panel, conditions: np.ndarray, offsets: np.ndarray,
               candidates: list[int], state_path: Path) -> dict:
    start = time.perf_counter()
    try:
        profiles, fit = prior._fit_panel(blocks, conditions, offsets, state_path)
    except (ValueError, RuntimeError, ArithmeticError, np.linalg.LinAlgError) as error:
        return {"status": "fit_or_sampling_failed", "failure_type": type(error).__name__,
                "failure_reason_private": str(error)[:500],
                "seconds": time.perf_counter() - start}
    score = (study.selection_score(profiles, panel, conditions, offsets, candidates)
             if profiles is not None else {"status": "fit_not_converged"})
    return {**score, **fit}


def select(*, exposure_receipt: Path, exposure_sha256: str, **args) -> dict:
    """Seal all choices and fit failures from calibration inputs only."""
    inputs, output, source, sealed, watched = _setup(args, exposure_receipt, exposure_sha256)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    start = time.perf_counter()
    panel, covariates = _common_panel(inputs, sealed, watched)
    conditions, offsets = pilot.panel_layout(panel, covariates)
    candidates = sealed["fixed_rate_candidate_indices"]
    plan = {
        "revision": study.REVISION, "protocol": study.PROTOCOL, "source": source,
        "experiment_sha256": inputs.experiment_sha256, "accepted_archive_set_sha256": inputs.archive_set_sha256,
        "exposure_sha256": exposure_sha256, "common_panel_sha256": sealed["common_panel_sha256"],
        "audit_contexts_sha256": sealed["development_evaluation_target"]["contexts_sha256"],
        "fixed_rate_candidate_indices": candidates,
    }
    prior._recheck(args, source, watched)
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / PLAN, plan)
    attempts = output / "subsets.private"
    attempts.mkdir(mode=0o700, exist_ok=False)
    blocks = {}
    for spec in inputs.calibration:
        block, state = reader.open_accepted_outing(spec, labels=True)
        require(state == watched[spec.archive], "budget_study_calibration_changed")
        blocks[spec.outing_id] = block
    results = []
    for index, subset in enumerate(sealed["subset_exposure"], start=1):
        selection_started = time.perf_counter()
        selected = [blocks[outing] for outing in subset["calibration_outing_ids"]]
        mask = np.empty((len(panel.contexts), pilot.DRAWS), dtype=bool)
        profiles = pilot.empirical_profiles(panel, {block.outing_id: block.y for block in selected}, exact_replay=mask)
        replay = study.realized_replay(mask, panel, subset)
        empirical = study.selection_score(profiles, panel, conditions, offsets, candidates)
        del profiles
        ar = _fit_score(selected, panel, conditions, offsets, candidates,
                        attempts / f"{index:02d}_ar_state.private.json")
        result = {
            "subset_index": index, "budget": subset["budget"], "calibration_frames": subset["calibration_frames"],
            "calibration_sequences": subset["calibration_sequences"],
            "calibration_outing_ids": subset["calibration_outing_ids"], "empirical_replay": replay,
            "choices": {"empirical": empirical, "one_state_ar": ar},
            "selection_seconds": time.perf_counter() - selection_started,
        }
        write(attempts / f"{index:02d}.private.json", result)
        results.append(result)
    plan_pin = reader.value_sha256(plan)
    original.pinned_json(output / PLAN, plan_pin)
    prior._recheck(args, source, watched)
    report = {
        **plan, "status": FROZEN, "plan_sha256": plan_pin,
        "subsets": results, "selection_wall_seconds": time.perf_counter() - start,
        "outer_held_numeric_opened": False, "inner_audit_numeric_opened": False,
    }
    write(output / CHOICES, report)
    return report


def _frozen_choices(output: Path, choices_sha256: str, source: dict, sealed: dict, exposure_sha256: str,
                    watched: dict) -> tuple[list[dict], list[int]]:
    path = original.metadata_path(output / CHOICES)
    watched[path] = file_state(path)
    frozen, _ = original.pinned_json(path, choices_sha256)
    require(frozen["status"] == FROZEN and frozen["source"] == source and frozen["revision"] == study.REVISION
            and frozen["exposure_sha256"] == exposure_sha256 and frozen["inner_audit_numeric_opened"] is False
            and frozen["outer_held_numeric_opened"] is False, "budget_study_frozen_choices_required")
    equal_json(frozen["protocol"], study.PROTOCOL, "budget_study_selection_protocol")
    plan_path = original.metadata_path(output / PLAN)
    watched[plan_path] = file_state(plan_path)
    plan, _ = original.pinned_json(plan_path, frozen["plan_sha256"])
    equal_json(plan, {key: frozen[key] for key in plan}, "budget_study_frozen_plan_parity")
    require(frozen["experiment_sha256"] == sealed["experiment_sha256"]
            and frozen["accepted_archive_set_sha256"] == sealed["accepted_archive_set_sha256"]
            and frozen["common_panel_sha256"] == sealed["common_panel_sha256"]
            and frozen["audit_contexts_sha256"] == sealed["development_evaluation_target"]["contexts_sha256"]
            and frozen["fixed_rate_candidate_indices"] == sealed["fixed_rate_candidate_indices"],
            "budget_study_frozen_identity")
    rows = frozen["subsets"]
    candidates = frozen["fixed_rate_candidate_indices"]
    require(len(rows) == len(sealed["subset_exposure"]), "budget_study_all_subsets_required")
    selected = set()
    for index, (row, expected) in enumerate(zip(rows, sealed["subset_exposure"]), start=1):
        require(row["subset_index"] == index and row["budget"] == expected["budget"]
                and row["calibration_outing_ids"] == expected["calibration_outing_ids"]
                and row["calibration_frames"] == expected["calibration_frames"]
                and row["calibration_sequences"] == expected["calibration_sequences"]
                and set(row["choices"]) == set(pilot.ARMS)
                and row["choices"]["empirical"]["status"] == "selected", "budget_study_frozen_subset_identity")
        subset_path = original.metadata_path(output / "subsets.private" / f"{index:02d}.private.json")
        watched[subset_path] = file_state(subset_path)
        original.pinned_json(subset_path, reader.value_sha256(row))
        for choice in row["choices"].values():
            if choice["status"] == "selected":
                require(choice["candidate"] in candidates and choice["prefix_candidate"] in candidates,
                        "budget_study_frozen_candidate")
                selected.add(choice["candidate"])
            else:
                require(choice["status"] in {"fit_not_converged", "fit_or_sampling_failed"},
                        "budget_study_invalid_fit_status")
    return rows, sorted(selected)


def audit(*, exposure_receipt: Path, exposure_sha256: str, choices_sha256: str, **args) -> dict:
    """Score frozen rate choices on the one accepted development outing."""
    inputs, output, source, sealed, watched = _setup(args, exposure_receipt, exposure_sha256)
    rows, candidates = _frozen_choices(output, choices_sha256, source, sealed, exposure_sha256, watched)
    target = sealed["development_evaluation_target"]
    attempt = output / "audit_attempt.private"
    prior._recheck(args, source, watched)
    attempt.mkdir(mode=0o700, exist_ok=False)
    write(attempt / "inputs.private.json", {"choices_sha256": choices_sha256, "target": target})
    start = time.perf_counter()
    spec = inputs.audit_outing
    covariates, state = reader.open_accepted_outing(spec, labels=False)
    watched[spec.archive] = state
    eligible = {sequence.index: sequence for sequence in prior._sequence_metadata(spec, covariates)}
    indices = [row["sequence_index"] for row in target["contexts"]]
    require(indices == sorted(set(indices)) and all(index in eligible for index in indices),
            "budget_study_audit_sequence_support")
    sequences = [eligible[index] for index in indices]
    equal_json([seq.record() for seq in sequences], target["contexts"], "budget_study_audit_context_parity")
    prior._recheck(args, source, watched)
    block, labelled_state = reader.open_accepted_outing(spec, labels=True)
    require(labelled_state == state, "budget_study_audit_changed")
    grid = study.audit_grid(block.y, covariates[:, 0], sequences, candidates)
    report = study.compare(rows, grid)
    failed = [row["subset_index"] for row in rows if row["choices"]["one_state_ar"]["status"] != "selected"]
    report.update(
        status=PARTIAL if failed else COMPLETE, revision=study.REVISION, protocol=study.PROTOCOL, source=source,
        choices_sha256=choices_sha256, exposure_sha256=exposure_sha256, audit_target=target,
        audit_candidates=grid, audit_seconds=time.perf_counter() - start, failed_ar_subset_indices=failed,
        outer_held_numeric_opened=False,
    )
    prior._recheck(args, source, watched)
    write(output / AUDIT, report)
    return report
