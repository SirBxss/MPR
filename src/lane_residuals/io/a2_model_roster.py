"""Restore the qualified PR #77 state for the original a2 development fold."""

from dataclasses import dataclass
import hashlib
from pathlib import Path

from ..domain.artifact_registry import require
from ..modeling.matched_ar_variants import MatchedARVariant
from ..workflows import matched_ar_variants as qualification
from . import artifact_registry as registry, development_experiment as original
from .numeric_export_inputs import equal
from .spatial_planner_pilot import _pinned_bytes, _verified_zip

QUALIFICATION_TREE = "aa33addda8f0766483d4bd11643d9fca68c999ac"
QUALIFICATION_RUNTIME = "26eae2a9f821e5d3a53a9bb337fd671c4a25eb47db7d548095c5bc4a6be50a40"


@dataclass(frozen=True)
class QualifiedVariant:
    state: MatchedARVariant
    admission: dict
    model_sha256: str
    plan_sha256: str


def load_qualified_variant(path: Path, pin: str, marker: dict, original_pin: str, accepted, runtime: dict) -> QualifiedVariant:
    """Verify the complete result and restore only the admitted original-fold model."""
    with _verified_zip(_pinned_bytes(path, pin)) as (archive, sums):
        root = "matched_ar_variants/"

        def read(name):
            return registry.decode(archive.read(root + name))

        plan = read(qualification.PLAN)
        authorization = read(qualification.AUTHORIZATION)
        claim = read(qualification.CLAIM)
        result = read(qualification.RESULT)
        plan_pin, authorization_pin = (sums[root + n] for n in (qualification.PLAN, qualification.AUTHORIZATION))
        equal(plan["protocol"], qualification.PROTOCOL, "model_roster_qualification_protocol")
        equal(plan["source"], result["source"], "model_roster_qualification_source_drift")
        source = plan["source"]
        require(source["consumer_git_tree"] == QUALIFICATION_TREE
                and source["consumer_runtime_source_sha256"] == QUALIFICATION_RUNTIME
                and source["consumer_runtime_versions"] == runtime, "model_roster_reviewed_qualification_source")
        require(plan["status"] == qualification.PLAN_READY and result["status"] == qualification.COMPLETE
                and result["scope"] == authorization["scope"] == qualification.PROTOCOL["scope"]
                and all(result[name] is False for name in ("accepted_models_refitted", "final_evaluation_performed",
                                                          "planner_selection_performed")),
                "model_roster_qualification_scope")
        require(plan["approval_revision"] == authorization["approval_revision"] == qualification.APPROVAL_REVISION
                and plan["owner_statement"] == authorization["owner_statement"] == qualification.OWNER_STATEMENT
                and plan["new_real_fit_authorized"] is False and authorization["new_real_fit_authorized"] is True
                and result["approved_plan_sha256"] == claim["approved_plan_sha256"] == authorization["approved_plan_sha256"] == plan_pin
                and result["authorization_sha256"] == claim["authorization_sha256"] == authorization_pin
                and claim["status"] == "claimed_preserve_attempt", "model_roster_qualification_approval_binding")
        design = {"original_cohort_sha256": marker["original_cohort_sha256"],
                  "row_manifest_sha256": marker["row_manifest_sha256"], "protocol": qualification.FIT_DESIGN}
        require(claim["design_sha256"] == hashlib.sha256(original.encoded(design)).hexdigest()
                and plan["original_cohort_sha256"] == marker["original_cohort_sha256"]
                and plan["row_manifest_sha256"] == marker["row_manifest_sha256"]
                and plan["original_experiment_sha256"] == original_pin
                and plan["flow_experiment_sha256"] == accepted.flow_experiment_sha256
                and plan["flow_result_sha256"] == accepted.flow_result_sha256,
                "model_roster_qualification_original_lineage")
        folds = [entry["fold"] for entry in plan["folds"]]
        require(folds == marker["folds"] and len(folds) == result["total_development_folds"] == 7,
                "model_roster_qualification_fold_report")
        development = {fold["validation_outing"] for fold in folds}
        excluded = set(plan["excluded_original_final_outings"])
        require(len(development) == 7 and len(excluded) == 2 and not development & excluded
                and sorted(excluded) == authorization["excluded_original_final_outings"]
                and all(set(fold["training_outings"]) == development - {fold["validation_outing"]} for fold in folds),
                "model_roster_qualification_population")

        entries = {(row["fold_id"], row["variant"]): row for row in result["fold_results"]}
        expected = {(fold["fold_id"], variant) for fold in folds for variant in qualification.CONFIGS}
        require(set(entries) == expected and len(result["fold_results"]) == len(expected),
                "model_roster_qualification_result_coverage")
        names = {qualification.PLAN, qualification.AUTHORIZATION, qualification.CLAIM, qualification.RESULT}
        for (fold_id, variant), row in entries.items():
            prefix = f"{fold_id}/{variant}/"
            receipt = prefix + "qualification.private.json"
            require(root + receipt in sums, "model_roster_qualification_fold_receipt_required")
            names.add(receipt)
            equal(read(receipt), row, "model_roster_qualification_row_binding")
            status = row.get("status")
            require(status in ("qualified", "fit_not_converged", "fit_failed", "sampler_failed",
                               "coefficient_parity_failed"), "model_roster_qualification_fold_status")
            has_fit, has_model = "fit_sha256" in row, "model_sha256" in row
            # A sampler failure can occur on either side of model serialization.
            require(has_fit == (status != "fit_failed") and (status == "sampler_failed" or has_model == has_fit),
                    "model_roster_qualification_fold_artifacts")
            for kind in ("fit", "model"):
                key = kind + "_sha256"
                if key in row:
                    name = prefix + kind + ".private.json"
                    require(root + name in sums and row[key] == sums[root + name],
                            "model_roster_qualification_fold_hashes")
                    names.add(name)
        require(set(sums) == {root + name for name in names}, "model_roster_qualification_member_census")
        admission = qualification._planner_admission(result["fold_results"], len(folds))
        equal(admission, result["planner_admission"], "model_roster_qualification_admission_changed")
        require(admission["frozen_cap_ar"]["status"] == "eligible"
                and all(row["one_state_coefficient_parity"]["passed"] is True
                        for row in entries.values() if row["variant"] == "frozen_cap_ar"),
                "model_roster_frozen_cap_qualification_required")

        fold = accepted.layout["fold"]
        entry = next(row for row in plan["folds"] if row["fold"] == fold)
        equal(entry["accepted_models_sha256"], accepted.layout["saved_model_sha256"], "model_roster_accepted_fold_states")
        model_name = f"{fold['fold_id']}/frozen_cap_ar/model.private.json"
        state = MatchedARVariant.from_dict(read(model_name))
        require(state.model.config.state_count == 1 and state.model.to_dict()["converged"] is True
                and state.transform_source.training_rows == entry["training"]["frames"] == accepted.layout["training_pool_rows"],
                "model_roster_qualified_frozen_training_rows")
        return QualifiedVariant(state, admission, sums[root + model_name], plan_pin)
