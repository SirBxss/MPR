"""Seal common-panel replay exposure and a separate development evaluation target."""

from pathlib import Path

from ..domain import a2_budget_pilot as pilot, a2_replay_exposure as exposure
from ..domain import planner_parameter_selection as a2
from ..domain.artifact_registry import require
from ..io import a2_budget_pilot as reader, artifact_registry as registry, development_experiment as original
from ..io.numeric_export_inputs import equal as equal_json
from ..io.recording_ingestion import file_state
from . import a2_budget_pilot as prior, a2_repeated_budget as support
from .locked_development_export import write

RECEIPT = "repeated_budget_replay_exposure.private.json"
READY = "a2_repeated_budget_replay_exposure_ready"
STOPPED = "a2_repeated_budget_replay_exposure_stopped"
PR63_TREE = "4e41516faea99606acefac8844d94d77a5b935cc"
PR63_RUNTIME = "1b2eefa2978b05390ab8c09dad3830f1f84e523e23316fecfd32215f869ec330"


def _evaluation_target(inputs: reader.PilotInputs, manifest: dict, manifest_sha256: str,
                       subsets: list[dict]) -> dict:
    """Recover the already used inner-audit rows from accepted, pre-outcome context metadata."""
    spec = inputs.audit_outing
    calibration = [row.outing_id for row in inputs.calibration]
    require(spec.outing_id == inputs.audit and inputs.audit not in {inputs.outer_held, *calibration}
            and all(inputs.audit not in row["outing_ids"] for row in subsets)
            and all(spec.numeric_sha256 != row.numeric_sha256 and spec.archive_sha256 != row.archive_sha256
                    for row in inputs.calibration), "replay_evaluation_overlaps_calibration")
    require(manifest["revision"] == a2.REVISION, "replay_evaluation_manifest_revision")
    folds = [row for row in manifest["folds"] if row["fold"]["validation_outing"] == inputs.outer_held]
    require(len(folds) == 1 and folds[0]["fold"]["training_outings"] == [*calibration, inputs.audit],
            "replay_evaluation_accepted_fold_roles")
    target_rows = [row for row in folds[0]["training_contexts"] if row["outing_id"] == inputs.audit]
    indices = [row["original_sequence_index"] for row in target_rows]
    offsets = spec.rows["conditioned_sequence_offsets"]
    times = spec.rows["estimate_source_time_ns_decimal"]
    require(len(indices) == a2.CONTEXTS_PER_OUTING
            and all(type(index) is int and 0 <= index < len(offsets) - 1 for index in indices)
            and indices == sorted(set(indices)), "replay_evaluation_sequence_selection")
    contexts = []
    for row, index in zip(target_rows, indices):
        lo, hi = offsets[index:index + 2]
        stamps = [int(value) for value in times[lo:hi]]
        intervals = tuple(b - a for a, b in zip(stamps, stamps[1:]))
        require(hi - lo >= 3 and hi - lo == row["frame_count"]
                and row["original_start_row"] == lo and row["original_stop_row"] == hi
                and row["source_start_ns_decimal"] == times[lo]
                and all(a2.BASE.minimum_dt_s * 1e9 <= dt <= a2.BASE.maximum_dt_s * 1e9 for dt in intervals)
                and list(intervals) == row["interval_ns"], "replay_evaluation_source_clock_parity")
        contexts.append(pilot.Sequence(inputs.audit, index, lo, hi, intervals).record())
    return {
        "scope": "previously_consulted_inner_development_audit",
        "accepted_a2_manifest_sha256": manifest_sha256, "outing_id": inputs.audit,
        "numeric_sha256": spec.numeric_sha256, "archive_sha256": spec.archive_sha256,
        "contexts": contexts, "sequence_count": len(contexts),
        "frame_count": sum(row["frame_count"] for row in contexts),
        "contexts_sha256": reader.value_sha256(contexts),
        "disjoint_from_every_calibration_subset": True,
    }


def preflight(*, preflight: Path, preflight_sha256: str, rate_receipt: Path,
              rate_receipt_sha256: str, support_receipt: Path, support_receipt_sha256: str,
              evaluation_manifest: Path, evaluation_manifest_sha256: str, **args) -> dict:
    """Replay the accepted support contract, with no fit, sampling, or outcome scoring."""
    plan, rate_design, watched_receipts = support._load_receipts(
        preflight, preflight_sha256, rate_receipt, rate_receipt_sha256, args)
    support_receipt = original.metadata_path(support_receipt)
    evaluation_manifest = original.metadata_path(evaluation_manifest)
    watched_receipts.update({path: file_state(path) for path in (support_receipt, evaluation_manifest)})
    stored, _ = original.pinned_json(support_receipt, support_receipt_sha256)
    manifest, _ = original.pinned_json(evaluation_manifest, evaluation_manifest_sha256)
    source63 = stored["source"]
    require(stored["status"] == support.READY and source63["consumer_git_tree"] == PR63_TREE
            and source63["consumer_runtime_source_sha256"] == PR63_RUNTIME,
            "replay_pr63_reviewed_source")
    inputs, output, source = prior._setup(args)
    registry.separate_output(output, [path.parent for path in watched_receipts])
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    for predecessor in (rate_design["source"], source63):
        equal_json(predecessor["consumer_runtime_versions"], source["consumer_runtime_versions"],
                   "replay_predecessor_runtime_versions")
    replayed, common, watched = support._replay_support(
        inputs, plan, rate_design, source63, preflight_sha256, rate_receipt_sha256)
    equal_json(replayed, stored, "replay_pr63_full_receipt_parity")
    findings = replayed["support"]
    target = _evaluation_target(inputs, manifest, evaluation_manifest_sha256, findings["subsets"])
    coverage = {key: findings[key] for key in (
        "parent_context_count", "common_context_count", "common_contexts_by_outing",
        "parent_frame_length_histograms_by_outing", "common_frame_length_histograms_by_outing")}
    reasons = []
    if min(coverage["common_contexts_by_outing"].values()) < exposure.PROTOCOL["minimum_common_contexts_per_outing"]:
        reasons.append("calibration_outing_below_common_context_floor")
    results = {
        "revision": exposure.REVISION, "protocol": exposure.PROTOCOL, "source": source,
        "status": STOPPED if reasons else READY, "stop_reasons": reasons,
        "experiment_sha256": inputs.experiment_sha256, "accepted_archive_set_sha256": inputs.archive_set_sha256,
        "pr60_preflight_sha256": preflight_sha256, "pr62_rate_receipt_sha256": rate_receipt_sha256,
        "pr63_support_receipt_sha256": support_receipt_sha256, "common_panel_sha256": replayed["common_panel_sha256"],
        "fixed_rate_candidate_indices": replayed["fixed_rate_candidate_indices"],
        "coverage": coverage, "common_contexts": findings["common_contexts"],
        "subset_exposure": exposure.exposure(common, findings["subsets"]), "development_evaluation_target": target,
        "residual_arrays_decoded": False, "model_fit_attempted": False, "sampling_attempted": False,
        "outer_held_numeric_opened": False, "inner_audit_numeric_opened": False,
        "calibration_budget_selection_authorized": False,
    }
    prior._recheck(args, source, {**watched, **watched_receipts})
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / RECEIPT, results)
    return results
