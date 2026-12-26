"""Qualify two fixed AR recipes on the original, locked development folds."""

from dataclasses import asdict, dataclass
import hashlib
import os
from pathlib import Path
import subprocess
from time import perf_counter

import numpy as np

from ..domain.artifact_registry import require
from ..domain.sequence_dataset import PaddedSequenceDataset
from ..io import artifact_registry as registry
from ..io import development_experiment as original
from ..io.development_one_state import layout
from ..io.planner_parameter_selection import load_families
from ..io.recording_ingestion import file_state
from ..modeling.matched_ar_variants import CONFIGS, RESTARTS, REVISION, MatchedARVariant
from ..modeling.matched_gaussian import MatchedGaussian
from ..modeling.matched_one_state_ar import MAX_SAMPLED_PADDED_FRAMES, OneStateAR, padded_blocks
from .development_experiment import project_lock, source_guard
from .development_one_state import durable_parents
from .locked_development_export import package, write
from .sequence_aiohmm import RESTART_SEED_STRIDE, _fit_restarts

PLAN = "fit_plan.private.json"
AUTHORIZATION = "fit_authorization.private.json"
CLAIM = "fit_attempt.private.json"
RESULT = "fit_qualification.private.json"
AFTER_CLAIM_FAILURE = "fit_failure_after_claim.private.json"
SAMPLE_COUNT = 32
SAMPLE_SEED = 20261022
PLAN_READY = "matched_ar_variant_fit_plan_ready"
COMPLETE = "matched_ar_variant_qualification_complete"
APPROVAL_REVISION = "matched_ar_variants_owner_approval_v2"
OWNER_STATEMENT = (
    "The two original final-test outings were scored in PR #75. Their recordings, residuals and results "
    "were excluded from fitting, configuring and selecting these two recipes."
)
ADMISSION_RULE = (
    "A variant is eligible for the matched planner comparison only if all seven folds qualify "
    "and all three starts per fold complete without fit errors. Record an ineligible variant and "
    "its reasons in the comparison roster. Preserve this attempt and use a separate prospective "
    "protocol for any changed recipe."
)
COEFFICIENT_TOLERANCES = {"rtol": 1e-8, "atol": 1e-10}

# Retain the original attempt identity for these same fit recipes and folds.
FIT_DESIGN = {
    "contract_revision": REVISION,
    "configurations": {name: config.to_dict() for name, config in CONFIGS.items()},
    "restarts_per_variant_and_fold": RESTARTS,
    "restart_seed_stride": RESTART_SEED_STRIDE,
    "restart_selection": "highest_finite_standardized_training_joint_likelihood",
    "transform": "unchanged_accepted_conditional_gaussian_training_fold",
    "sampling": "free_running_development_validation_conditions_and_original_resets",
    "probe_draws": SAMPLE_COUNT,
    "probe_seed_base": SAMPLE_SEED,
    "qualification": "selected_fit_converged_and_state_roundtrip_and_finite_draw_parity",
    "scope": "development_fit_and_sampler_qualification",
}
PROTOCOL = {
    **FIT_DESIGN,
    "qualification": (
        "selected_fit_converged_and_state_roundtrip_and_finite_draw_parity"
        "_and_frozen_cap_one_state_coefficient_parity"
    ),
    "one_state_coefficient_tolerances": COEFFICIENT_TOLERANCES,
    "planner_admission_rule": ADMISSION_RULE,
}


@dataclass(frozen=True)
class Request:
    project: Path
    source: Path
    output: Path
    flow_experiment: Path
    flow_result: Path
    flow_experiment_sha256: str
    flow_result_sha256: str
    expected_tree: str
    expected_runtime: str

    @property
    def result_zip(self):
        return self.output.with_name(self.output.name + "_results.zip")


@dataclass(frozen=True)
class Fold:
    identity: dict
    transform: MatchedGaussian
    accepted_one_state: OneStateAR
    training: PaddedSequenceDataset
    validation_features: np.ndarray
    validation_offsets: np.ndarray


def _checked_request(request):
    paths = {name: original.metadata_path(getattr(request, name)) for name in
             ("project", "source", "output", "flow_experiment", "flow_result")}
    request = Request(**{**asdict(request), **paths})
    require(request.flow_result.suffix == ".zip", "matched_ar_variant_flow_result_zip_required")
    for path in (request.output, request.result_zip):
        registry.separate_output(path, [request.project / "data", request.flow_experiment, request.flow_result])
        require(not any(os.path.lexists(parent / marker) for parent in path.parents
                        for marker in ("experiment.json", "run_receipt.json", PLAN)),
                "matched_ar_variant_output_inside_immutable_evidence")
        for checkout in (request.project, request.source):
            require(not checkout.is_relative_to(path) and (
                not path.is_relative_to(checkout) or path.is_relative_to(checkout / "outputs/models/private")
            ), "matched_ar_variant_private_output_location")
    require(not os.path.lexists(request.result_zip), "matched_ar_variant_preserve_result_zip")
    return request


def _prepare(request):
    source = source_guard(request.source, request.expected_tree, request.expected_runtime)
    evidence_state = file_state(request.flow_result)
    native, marker, original_marker, families = load_families(
        request.project, request.flow_experiment, request.flow_experiment_sha256,
        request.flow_result, request.flow_result_sha256,
    )
    inputs = native.one_state_inputs.temporal_inputs.previous_inputs
    blocks = {block.outing_id: block for block in inputs.blocks}
    roles = inputs.context.cohort["outings"]
    development = {row["outing_id"] for row in roles if row["cohort_role"] == "development"}
    excluded = sorted(row["outing_id"] for row in roles if row["cohort_role"] == "final_test")
    folds = original_marker["folds"]
    require(len(excluded) == 2 and len(folds) == len(blocks) == 7 and set(blocks) == development
            and not development.intersection(excluded)
            and folds == marker["folds"] and [fold["validation_outing"] for fold in folds] == sorted(blocks),
            "matched_ar_variant_frozen_development_population")

    prepared = []
    for index, fold in enumerate(folds):
        held = fold["validation_outing"]
        training_ids = fold["training_outings"]
        require(training_ids == sorted(development - {held}), "matched_ar_variant_exact_training_outings")
        family = families[fold["fold_id"]]
        base = family.temporal.gaussian
        training = padded_blocks([blocks[outing] for outing in training_ids], base)
        validation = blocks[held]
        max_validation_length = int(max(np.diff(validation.offsets)))
        require(training.frame_count == base.training_rows and sum(training.lengths - 1) > 0
                and SAMPLE_COUNT * (len(validation.offsets) - 1) * max_validation_length <= MAX_SAMPLED_PADDED_FRAMES,
                "matched_ar_variant_training_or_probe_support")
        identity = {
            "fold": fold,
            "accepted_models_sha256": family.hashes,
            "training": layout(training),
            "development_validation_archive_sha256": validation.archive.summary_sha256,
            "validation_rows": len(validation.x),
            "validation_sequences": len(validation.offsets) - 1,
            "initialization_seeds": [
                CONFIGS["frozen_cap_ar"].initialization_seed
                + (index * RESTARTS + restart) * RESTART_SEED_STRIDE
                for restart in range(RESTARTS)
            ],
            "sampling_seed": SAMPLE_SEED + index,
        }
        prepared.append(Fold(identity, base, family.temporal.one_state, training, validation.x, validation.offsets))

    plan = {
        "status": PLAN_READY,
        "approval_revision": APPROVAL_REVISION,
        "owner_statement": OWNER_STATEMENT,
        "protocol": PROTOCOL,
        "source": source,
        "flow_experiment_sha256": request.flow_experiment_sha256,
        "flow_result_sha256": request.flow_result_sha256,
        "original_experiment_sha256": marker["original_gaussian_experiment_sha256"],
        "original_cohort_sha256": original_marker["original_cohort_sha256"],
        "row_manifest_sha256": original_marker["row_manifest_sha256"],
        "excluded_original_final_outings": excluded,
        "folds": [fold.identity for fold in prepared],
        "new_real_fit_authorized": False,
    }
    return plan, prepared, native, evidence_state


def _recheck(request, plan, native, evidence_state):
    native.unchanged()
    require(file_state(request.flow_result) == evidence_state, "matched_ar_variant_flow_evidence_changed")
    require(source_guard(request.source, request.expected_tree, request.expected_runtime) == plan["source"],
            "matched_ar_variant_source_changed")


def prepare(request):
    """Freeze the actual inputs and exact development-only fit scope."""
    request = _checked_request(request)
    require(not os.path.lexists(request.output), "matched_ar_variant_new_output_required")
    with project_lock(request.project):
        plan, _, native, evidence_state = _prepare(request)
        _recheck(request, plan, native, evidence_state)
        durable_parents(request.output.parent)
        request.output.mkdir(mode=0o700, exist_ok=False)
        registry._fsync_directory(request.output.parent)
        write(request.output / PLAN, plan)
    return plan


def _claim(request, plan, pin, authorization):
    design = {key: plan[key] for key in ("original_cohort_sha256", "row_manifest_sha256")}
    design["protocol"] = FIT_DESIGN
    design_sha = hashlib.sha256(original.encoded(design)).hexdigest()
    ledger = original.metadata_path(
        request.project / "outputs/fit_ledgers/private" / REVISION / (design_sha + ".started.json")
    )
    require(subprocess.run(["git", "-C", str(request.project), "check-ignore", "--no-index",
                            "--quiet", str(ledger)], capture_output=True).returncode == 0,
            "matched_ar_variant_private_ledger_must_be_ignored")
    require(not os.path.lexists(ledger), "matched_ar_variant_design_already_attempted")
    claim = {"status": "claimed_preserve_attempt", "design_sha256": design_sha,
             "approved_plan_sha256": pin,
             "authorization_sha256": hashlib.sha256(original.encoded(authorization)).hexdigest(),
             "output_directory_private": str(request.output)}
    durable_parents(ledger.parent)
    write(ledger, claim)
    return claim


def _one_state_coefficient_parity(reference, candidate):
    fields = ("initial_emission_coefficients", "emission_coefficients", "autoregressive_coefficients")
    expected, fitted = reference.to_dict(), candidate.to_dict()
    differences = {}
    matches = []
    for field in fields:
        original_values, new_values = np.asarray(expected[field]), np.asarray(fitted[field])
        differences[field] = float(np.max(np.abs(original_values - new_values)))
        matches.append(bool(np.allclose(new_values, original_values, **COEFFICIENT_TOLERANCES)))
    return {"passed": all(matches), "maximum_absolute_difference_standardized": differences}


def _qualify(fold, variant, fold_index, directory):
    started = perf_counter()
    phase = "fit"
    row = {"variant": variant, "fold_id": fold.identity["fold"]["fold_id"]}
    try:
        model, report, restarts = _fit_restarts(
            fold.training, base_config=CONFIGS[variant], restart_count=RESTARTS,
            seed_offset=fold_index * RESTARTS * RESTART_SEED_STRIDE,
            scope=PROTOCOL["scope"], fold_id=row["fold_id"],
            held_out_drive_id=fold.identity["fold"]["validation_outing"],
        )
        require(report.validation_sequence_count == 0
                and [item["initialization_seed"] for item in restarts] == fold.identity["initialization_seeds"]
                and sum(item["selected"] for item in restarts) == 1
                and any(item["selected"] and item["initialization_seed"] == model.config.initialization_seed
                        for item in restarts), "matched_ar_variant_training_fit_contract")
        fit_path = directory / "fit.private.json"
        write(fit_path, {"selected": asdict(report), "restarts": restarts})
        row.update(
            fit_sha256=original.sha(fit_path),
            fit_seconds=perf_counter() - started,
            failed_restarts=sum(item["status"] == "failed" for item in restarts),
            selected_em_iterations=int(report.metrics["em_iteration_count"]),
            selected_rejected_em_updates=int(report.metrics["em_rejected_m_step_count"]),
            selected_first_fit_warning=next(iter(report.warnings), None),
        )

        phase = "sampler"
        state = MatchedARVariant(variant, fold.transform, model)
        path = directory / "model.private.json"
        write(path, state.to_dict())
        state_sha = original.sha(path)
        row["model_sha256"] = state_sha
        saved, _ = original.pinned_json(path, state_sha)
        restored = MatchedARVariant.from_dict(saved)
        if variant == "frozen_cap_ar":
            phase = "coefficient_parity"
            row["one_state_coefficient_parity"] = _one_state_coefficient_parity(
                fold.accepted_one_state.model, restored.model,
            )
            require(row["one_state_coefficient_parity"]["passed"], "matched_ar_variant_one_state_coefficient_parity")
        phase = "sampler"
        sample_args = {"sample_count": SAMPLE_COUNT, "seed": fold.identity["sampling_seed"]}
        draws = restored.sample(fold.validation_features, fold.validation_offsets, **sample_args)
        require(np.array_equal(draws, state.sample(fold.validation_features, fold.validation_offsets, **sample_args)),
                "matched_ar_variant_roundtrip_draw_parity")
        row.update(
            status="qualified" if report.metrics["em_converged"] == 1.0 else "fit_not_converged",
            validation_draw_shape=list(draws.shape),
            validation_draw_sha256=hashlib.sha256(np.asarray(draws, dtype="<f8").tobytes()).hexdigest(),
        )
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
        row.update(status=phase + "_failed", error_type=type(error).__name__, detail_private=str(error))
    row["wall_seconds"] = perf_counter() - started
    write(directory / "qualification.private.json", row)
    return row


def _planner_admission(rows, fold_count):
    admission = {}
    for variant in CONFIGS:
        arm = [row for row in rows if row["variant"] == variant]
        qualified = sum(row["status"] == "qualified" for row in arm)
        unavailable = [row["fold_id"] for row in arm if "failed_restarts" not in row]
        failed = sum(row.get("failed_restarts", 0) for row in arm)
        reasons = []
        if qualified != fold_count:
            reasons.append("incomplete_fold_qualification")
        if unavailable:
            reasons.append("restart_table_unavailable")
        if failed:
            reasons.append("failed_restarts")
        admission[variant] = {
            "status": "ineligible" if reasons else "eligible",
            "qualified_folds": qualified,
            "reported_failed_restarts": failed,
            "folds_without_restart_table": unavailable,
            "reasons": reasons,
        }
    return admission


def train(request, approved_plan_sha256):
    """Fit once under the owner's explicit approval of the sealed plan."""
    request = _checked_request(request)
    require(request.output.is_dir() and {path.name for path in request.output.iterdir()} == {PLAN},
            "matched_ar_variant_preserve_previous_attempt")
    saved, _ = original.pinned_json(request.output / PLAN, approved_plan_sha256)
    with project_lock(request.project):
        plan, folds, native, evidence_state = _prepare(request)
        require(saved == plan and original.sha(request.output / PLAN) == approved_plan_sha256,
                "matched_ar_variant_approved_plan_changed")
        _recheck(request, plan, native, evidence_state)
        authorization = {
            "contract_revision": REVISION,
            "approval_revision": plan["approval_revision"],
            "approved_plan_sha256": approved_plan_sha256,
            "scope": PROTOCOL["scope"],
            "new_real_fit_authorized": True,
            "owner_statement": plan["owner_statement"],
            "excluded_original_final_outings": plan["excluded_original_final_outings"],
        }
        claim = _claim(request, plan, approved_plan_sha256, authorization)
        rows = []
        phase = "record_authorization"
        active = None
        try:
            write(request.output / CLAIM, claim)
            write(request.output / AUTHORIZATION, authorization)
            phase = "fit_and_probe"
            for index, fold in enumerate(folds):
                for variant in CONFIGS:
                    active = {"fold_id": fold.identity["fold"]["fold_id"], "variant": variant}
                    print(f"Fitting {variant}, development fold {index + 1} of {len(folds)}.", flush=True)
                    directory = request.output / active["fold_id"] / variant
                    directory.mkdir(parents=True, mode=0o700, exist_ok=False)
                    rows.append(_qualify(fold, variant, index, directory))
            phase = "verify_and_package"
            active = None
            _recheck(request, plan, native, evidence_state)
            require(original.sha(request.output / PLAN) == approved_plan_sha256, "matched_ar_variant_plan_changed")
            admission = _planner_admission(rows, len(folds))
            report = {
                "status": COMPLETE, "scope": PROTOCOL["scope"], "source": plan["source"],
                "approved_plan_sha256": approved_plan_sha256,
                "authorization_sha256": original.sha(request.output / AUTHORIZATION),
                "qualified_folds": {variant: row["qualified_folds"] for variant, row in admission.items()},
                "planner_admission": admission,
                "total_development_folds": len(folds), "fold_results": rows,
                "accepted_models_refitted": False, "final_evaluation_performed": False,
                "planner_selection_performed": False,
            }
            write(request.output / RESULT, report)
            package(request.result_zip, [(request.output, "matched_ar_variants")])
        except (Exception, KeyboardInterrupt, SystemExit) as error:
            write(request.output / AFTER_CLAIM_FAILURE, {
                "status": "failed_preserve_attempt",
                "approved_plan_sha256": approved_plan_sha256,
                "phase": phase,
                "active_fit": active,
                "completed_fold_results": rows,
                "error_type": type(error).__name__,
                "detail_private": str(error),
            })
            raise
    return report
