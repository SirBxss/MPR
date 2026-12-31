"""Prepare and run the locked successor study's training-only selection."""

import argparse
from pathlib import Path

from ..io.development_experiment import sha
from ..workflows import a2_successor_budget as workflow

PATHS = ("project", "source", "experiment", "output", "selection-zip", "stage2-directory",
         "qualification-path", "historical-plan-path", "historical-choices-path")
DIGESTS = ("experiment-sha256", "archive-set-sha256", "expected-tree", "expected-runtime",
           "selection-sha256", "stage2-sha256", "stage2-evaluation-sha256", "qualification-pin",
           "lock-pin", "holdout-plan-pin", "historical-choices-pin")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "select"))
    for name in PATHS:
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in DIGESTS:
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--approve-plan-sha256")
    args = vars(parser.parse_args(argv))
    action, approved = args.pop("action"), args.pop("approve_plan_sha256")
    if (action == "select") != (approved is not None):
        parser.error("Pass --approve-plan-sha256 only with select.")
    pins = {name: args.pop(name) for name in ("selection_zip", "selection_sha256", "stage2_directory",
                                            "stage2_sha256", "stage2_evaluation_sha256")}
    extra = {name: args.pop(name) for name in ("qualification_path", "qualification_pin", "lock_pin", "holdout_plan_pin",
                                             "historical_plan_path", "historical_choices_path", "historical_choices_pin")}
    if action == "prepare":
        plan = workflow.prepare(args=args, pins=pins, **extra)
        print(plan["status"])
        print("Owner statement", plan["owner_statement"])
        print("Calibration subsets", len(plan["calibration_subsets"]))
        print("Common policy catalogue", len(plan["historical_panel"]["catalogue"]))
        print("Plan SHA-256", sha(args["output"] / workflow.PLAN))
    else:
        choices = workflow.select(approved_plan_sha256=approved, args=args, pins=pins, **extra)
        print(choices["status"])
        print("Completed subsets", len(choices["calibration_trials"]))
        print("Unavailable selector trials", len(choices["unavailable_selector_trials"]))
        print("Choice SHA-256", sha(args["output"] / workflow.CHOICES))
    print("Private run directory", args["output"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
