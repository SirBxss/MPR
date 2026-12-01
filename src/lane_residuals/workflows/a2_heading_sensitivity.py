"""Run a development screen anchored to the frozen repeated-budget result."""

from pathlib import Path

from ..domain import a2_budget_pilot as pilot, a2_budget_study as study, a2_heading_sensitivity as screen
from ..domain.artifact_registry import require
from ..io import artifact_registry as registry, development_experiment as original
from ..io.numeric_export_inputs import equal as equal_json
from ..io.recording_ingestion import file_state
from . import a2_budget_pilot as prior, a2_budget_study as repeated
from .locked_development_export import write

RECEIPT = "heading_sensitivity.private.json"
READY = "a2_heading_sensitivity_ready_for_development_review"
STOPPED = "a2_heading_sensitivity_stopped"
PR65_TREE = "1735164c47d088e1ddd16e35ab5f03d25516a242"
PR65_RUNTIME = "c920476a329fb4dd8e92d2ff1051d2eca3ae21a5c19c69f25daee391c3e91a2e"
PR66_INITIAL_TREE = "fc5fda0798e0b560344aa294d82bb4fc7f7a7e96"
PR66_INITIAL_RUNTIME = "b750f0dd2d6a30767879321ec086f172f42516f74d644aa9c8b89bb846090c33"


def _frontier(choices: dict, sealed: dict, exposure_sha256: str, source: dict) -> int:
    predecessor = choices["source"]
    require(choices["status"] == repeated.FROZEN and choices["revision"] == study.REVISION
            and predecessor["consumer_git_tree"] == PR65_TREE
            and predecessor["consumer_runtime_source_sha256"] == PR65_RUNTIME
            and choices["inner_audit_numeric_opened"] is False
            and choices["outer_held_numeric_opened"] is False, "heading_screen_reviewed_pr65_choices_required")
    equal_json(predecessor["consumer_runtime_versions"], source["consumer_runtime_versions"],
               "heading_screen_pr65_runtime_versions")
    equal_json(choices["protocol"], study.PROTOCOL, "heading_screen_pr65_protocol")
    target = sealed["development_evaluation_target"]
    require(choices["exposure_sha256"] == exposure_sha256
            and choices["audit_contexts_sha256"] == target["contexts_sha256"]
            and all(choices[key] == sealed[key] for key in ("experiment_sha256", "accepted_archive_set_sha256",
                    "common_panel_sha256", "fixed_rate_candidate_indices")), "heading_screen_pr65_lineage")
    frontier = sealed["fixed_rate_candidate_indices"][-1]
    subsets = sealed["subset_exposure"]
    require(len(choices["subsets"]) == len(subsets), "heading_screen_pr65_subset_count")
    for index, (saved, expected) in enumerate(zip(choices["subsets"], subsets), start=1):
        arms = saved["choices"]
        require(saved["subset_index"] == index and saved["budget"] == expected["budget"]
                and saved["calibration_outing_ids"] == expected["calibration_outing_ids"]
                and set(arms) == set(pilot.ARMS)
                and all(arm["status"] == "selected" and arm["candidate"] == arm["prefix_candidate"] == frontier
                        and arm["upper_frontier"] is True and arm["prefix_agrees"] is True for arm in arms.values()),
                "heading_screen_pr65_unanimous_frontier_required")
    return frontier


def preflight(*, exposure_receipt: Path, exposure_sha256: str, choices_receipt: Path, choices_sha256: str,
              previous_receipt: Path | None = None, previous_sha256: str | None = None, **args) -> dict:
    """Bind the baseline and common panel before checking synthetic sensitivity."""
    choice_path = original.metadata_path(choices_receipt)
    choice_state = file_state(choice_path)
    choices, _ = original.pinned_json(choice_path, choices_sha256)
    inputs, output, source, sealed, watched = repeated._setup(args, exposure_receipt, exposure_sha256)
    watched[choice_path] = choice_state
    registry.separate_output(output, [choice_path.parent])
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    frontier = _frontier(choices, sealed, exposure_sha256, source)
    require((previous_receipt is None) == (previous_sha256 is None), "heading_upper_parent_pair_required")
    lineage = {
        "experiment_sha256": inputs.experiment_sha256, "accepted_archive_set_sha256": inputs.archive_set_sha256,
        "pr64_exposure_sha256": exposure_sha256, "pr65_choices_sha256": choices_sha256,
        "common_panel_sha256": sealed["common_panel_sha256"], "baseline_rate_candidate": frontier,
        "fixed_curvature_rate_weight": study.CONFIGS[frontier].weight_curvature_rate,
    }
    previous = None
    if previous_receipt is not None:
        path = original.metadata_path(previous_receipt)
        registry.separate_output(output, [path.parent])
        watched[path] = file_state(path)
        previous, _ = original.pinned_json(path, previous_sha256)
        reviewed = previous["source"]
        require(previous["revision"] == screen.REVISION and previous["status"] == STOPPED
                and reviewed["consumer_git_tree"] == PR66_INITIAL_TREE
                and reviewed["consumer_runtime_source_sha256"] == PR66_INITIAL_RUNTIME
                and all(previous[key] is False for key in (
                    "residual_arrays_decoded", "model_fit_attempted", "inner_audit_numeric_opened",
                    "outer_held_numeric_opened", "independent_outcomes_authorized")),
                "heading_upper_stopped_parent_required")
        equal_json(reviewed["consumer_runtime_versions"], source["consumer_runtime_versions"],
                   "heading_upper_parent_runtime_versions")
        equal_json(previous["protocol"], screen.PROTOCOL, "heading_upper_parent_protocol")
        equal_json({key: previous[key] for key in lineage}, lineage, "heading_upper_parent_lineage")
    panel, covariates = repeated._common_panel(inputs, sealed, watched)
    baseline = study.CONFIGS[frontier]
    result = screen.diagnose(panel, covariates, baseline)
    if previous is not None:
        equal_json(previous["screen"], result, "heading_upper_parent_replay_parity")
        upper = len(screen.BALANCE_FRACTIONS)
        require(upper in result["feasible_candidates"]
                and any(row["choice"] == upper for row in result["synthetic_covariance_probes"]),
                "heading_upper_parent_requires_top_edge_choice")
        result = screen.diagnose(panel, covariates, baseline, extend_upper=True)
    report = {
        "revision": screen.REVISION, "protocol": screen.PROTOCOL, "source": source,
        "status": STOPPED if result["stop_reasons"] else READY,
        **lineage,
        "screen": result,
        "residual_arrays_decoded": False, "model_fit_attempted": False, "inner_audit_numeric_opened": False,
        "outer_held_numeric_opened": False, "independent_outcomes_authorized": False,
    }
    if previous is not None:
        report.update(revision=screen.UPPER_REVISION, protocol=screen.UPPER_PROTOCOL, initial_heading_sha256=previous_sha256)
    prior._recheck(args, source, watched)
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / RECEIPT, report)
    return report
