"""Plan or run the two split-matched development AR variant qualifications."""

import argparse
from pathlib import Path

from ..io.development_experiment import sha
from ..workflows import matched_ar_variants as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="phase", required=True)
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
    approval = args.pop("approve_plan_sha256", None)
    request = workflow.Request(**args)
    if phase == "prepare":
        plan = workflow.prepare(request)
        print(plan["status"])
        print("Development folds", len(plan["folds"]))
        print("Excluded original final outings", len(plan["excluded_original_final_outings"]))
        print("Plan SHA-256", sha(request.output / workflow.PLAN))
        print("Private plan", request.output / workflow.PLAN)
    else:
        report = workflow.train(request, approval)
        print(report["status"])
        for variant, count in report["qualified_folds"].items():
            print(variant, "qualified folds", count, "of", report["total_development_folds"])
        print("Private result", request.result_zip)
        print("Result SHA-256", sha(request.result_zip))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
