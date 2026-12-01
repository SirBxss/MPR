"""Bind the accepted development panel and heading closure before a synthetic screen."""

from dataclasses import replace
from pathlib import Path

from ..domain import a2_budget_study as study, a2_heading_sensitivity as heading
from ..domain import a2_persistent_deviation as deviation
from ..domain.artifact_registry import require
from ..io import artifact_registry as registry, development_experiment as original
from ..io.numeric_export_inputs import equal as equal_json
from ..io.recording_ingestion import file_state
from . import a2_budget_pilot as prior, a2_budget_study as repeated, a2_heading_sensitivity as closure
from .locked_development_export import write

RECEIPT = "persistent_deviation.private.json"
READY = "a2_persistent_deviation_ready_for_development_review"
STOPPED = "a2_persistent_deviation_stopped"
PR66_TREE = "3abda39cfeb6c8217518f157bc6aeb0bf3e35c1d"
PR66_RUNTIME = "aab0c194503c3d4d680b946f7cfc95749c0cca5f981edc5ad3c4a070144cfee8"


def preflight(*, exposure_receipt: Path, exposure_sha256: str, heading_receipt: Path, heading_sha256: str, **args) -> dict:
    """Use sealed metadata only. Never open labels, fit models or score the audit."""
    path = original.metadata_path(heading_receipt)
    state = file_state(path)
    closed, _ = original.pinned_json(path, heading_sha256)
    inputs, output, source, exposed, watched = repeated._setup(args, exposure_receipt, exposure_sha256)
    registry.separate_output(output, [path.parent])
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    watched[path] = state
    parent_source = closed["source"]
    require(closed["revision"] == heading.UPPER_REVISION and closed["status"] == closure.STOPPED
            and parent_source["consumer_git_tree"] == PR66_TREE
            and parent_source["consumer_runtime_source_sha256"] == PR66_RUNTIME
            and all(closed[key] is False for key in ("residual_arrays_decoded", "model_fit_attempted",
                    "inner_audit_numeric_opened", "outer_held_numeric_opened", "independent_outcomes_authorized")),
            "persistent_deviation_reviewed_heading_stop_required")
    equal_json(parent_source["consumer_runtime_versions"], source["consumer_runtime_versions"],
               "persistent_deviation_heading_runtime_versions")
    equal_json(closed["protocol"], heading.UPPER_PROTOCOL, "persistent_deviation_heading_protocol")
    frontier = exposed["fixed_rate_candidate_indices"][-1]
    require(closed["baseline_rate_candidate"] == frontier and closed["pr64_exposure_sha256"] == exposure_sha256
            and all(closed[key] == exposed[key] for key in ("experiment_sha256", "accepted_archive_set_sha256",
                    "common_panel_sha256")), "persistent_deviation_heading_lineage")
    prior_screen = closed["screen"]
    chosen = prior_screen["candidates"][-1]
    feasible = prior_screen["feasible_candidates"]
    probes = prior_screen["synthetic_covariance_probes"]
    require(feasible and not chosen["nominal_gate_failures"] and chosen["candidate"] == max(feasible)
            and chosen["heading_weight"] == 4 * prior_screen["equal_cost_heading_weight"]
            and {(row["sigma_m"], row["rho"]) for row in probes} ==
            {(rms, rho) for rms in deviation.SIGMAS_M for rho in deviation.RHOS}
            and len(probes) == len(deviation.SIGMAS_M) * len(deviation.RHOS)
            and all(row["choice"] == chosen["candidate"] for row in probes)
            and "passive_probe_recovery_failed" in prior_screen["nominal_only_boundary"]["nominal_gate_failures"],
            "persistent_deviation_shared_bounded_heading_choice_required")
    config = replace(study.CONFIGS[frontier], weight_heading=chosen["heading_weight"])
    require(config.weight_curvature_rate == closed["fixed_curvature_rate_weight"],
            "persistent_deviation_curvature_rate_identity")
    panel, covariates = repeated._common_panel(inputs, exposed, watched)
    report = deviation.diagnose(panel, covariates, config)
    result = {
        "status": STOPPED if report["stop_reasons"] else READY, "revision": deviation.REVISION,
        "protocol": deviation.PROTOCOL, "source": source, "report": report,
        "experiment_sha256": inputs.experiment_sha256, "archive_set_sha256": inputs.archive_set_sha256,
        "pr64_exposure_sha256": exposure_sha256, "pr66_heading_sha256": heading_sha256,
        "common_panel_sha256": exposed["common_panel_sha256"],
        "fixed_curvature_rate_weight": config.weight_curvature_rate, "fixed_heading_weight": config.weight_heading,
        "residual_arrays_decoded": False, "model_fit_attempted": False, "inner_audit_numeric_opened": False,
        "outer_held_numeric_opened": False, "independent_outcomes_authorized": False,
    }
    prior._recheck(args, source, watched)
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / RECEIPT, result)
    return result
