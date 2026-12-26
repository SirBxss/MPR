"""Plan or run the two split-matched development AR variant qualifications."""

import argparse
from pathlib import Path

from ..domain.artifact_registry import require
from ..io.development_experiment import pinned_json, sha
from ..workflows import matched_ar_variants as workflow


def _show_approval(plan: dict, digest: str) -> None:
    print("Owner statement")
    print(plan["owner_statement"])
    print("Eligibility rule")
    print(plan["protocol"]["planner_admission_rule"])
    print("Plan SHA-256", digest)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="phase", required=True)
    review = phases.add_parser("review", help="Display the sealed owner statement and eligibility rule.")
    review.add_argument("--output", type=Path, required=True)
    for phase in ("prepare", "train"):
        command = phases.add_parser(phase)
        for path in ("project", "source", "output", "flow-experiment", "flow-result"):
            command.add_argument("--" + path, type=Path, required=True)
        for pin in ("expected-tree", "expected-runtime", "flow-experiment-sha256", "flow-result-sha256"):
            command.add_argument("--" + pin, required=True)
        if phase == "train":
            command.add_argument("--approve-plan-sha256", required=True)
    args = vars(parser.parse_args(argv))
    phase = args.pop("phase")
    if phase == "review":
        path = args["output"] / workflow.PLAN
        digest = sha(path)
        plan, _ = pinned_json(path, digest)
        require(plan.get("approval_revision") == workflow.APPROVAL_REVISION
                and plan.get("status") == workflow.PLAN_READY
                and plan.get("owner_statement") == workflow.OWNER_STATEMENT
                and plan.get("protocol") == workflow.PROTOCOL,
                "matched_ar_variant_current_approval_plan_required")
        _show_approval(plan, digest)
        return 0
    approval = args.pop("approve_plan_sha256", None)
    request = workflow.Request(**args)
    if phase == "prepare":
        plan = workflow.prepare(request)
        print(plan["status"])
        print("Development folds", len(plan["folds"]))
        print("Excluded original final outings", len(plan["excluded_original_final_outings"]))
        _show_approval(plan, sha(request.output / workflow.PLAN))
        print("Private plan", request.output / workflow.PLAN)
    else:
        report = workflow.train(request, approval)
        print(report["status"])
        for variant, entry in report["planner_admission"].items():
            print(variant, "qualified folds", entry["qualified_folds"], "of", report["total_development_folds"],
                  "planner status", entry["status"], "reported failed starts", entry["reported_failed_restarts"])
            if entry["reasons"]:
                print("Eligibility reasons", ", ".join(entry["reasons"]))
        print("Private result", request.result_zip)
        print("Result SHA-256", sha(request.result_zip))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
