"""Seal or score the two frozen intact-window held planner policies."""

import argparse
from pathlib import Path

from ..workflows import a2_held_planner_comparison as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="phase", required=True)
    source_paths = ("source", "project", "experiment", "output")
    source_pins = ("expected-tree", "expected-runtime", "archive-set-sha256", "experiment-sha256")
    evidence_paths = ("selection-zip", "stage2-directory")
    evidence_pins = ("selection-sha256", "stage2-sha256", "stage2-evaluation-sha256", "held-cohort-sha256")
    for phase in ("plan", "score"):
        command = phases.add_parser(phase)
        for name in (*source_paths, *evidence_paths, "comparison-dir", "held-manifest"):
            command.add_argument("--" + name, type=Path, required=True)
        for name in (*source_pins, *evidence_pins, "choice-sha256", "stage1-sha256", "held-manifest-sha256"):
            command.add_argument("--" + name, required=True)
        if phase == "score":
            command.add_argument("--approved-plan-sha256", required=True)
    options = vars(parser.parse_args(argv))
    phase = options.pop("phase")
    args = {name.replace("-", "_"): options.pop(name.replace("-", "_")) for name in (*source_paths, *source_pins)}
    pins = {name.replace("-", "_"): options.pop(name.replace("-", "_")) for name in (*evidence_paths, *evidence_pins)}
    action = workflow.plan if phase == "plan" else workflow.score
    result = action(args=args, pins=pins, **options)
    print(result["status"])
    print("Reporting mode descriptive")
    for name in workflow.POLICIES:
        print(name, "frozen weights", result["policies"][name]["weights"])
    if phase == "plan":
        print("Recorded capture approval verified")
        print("Locked held outings", len(result["support"]))
        for oid, row in result["support"].items():
            print(oid, "eligible sequences", row["eligible_sequences"])
    else:
        for oid, row in result["outings"].items():
            print(oid, "matched sequences", len(row["selected_sequences"]),
                  "joint minus rate percent", f"{row['joint_minus_rate_percent']:.6g}")
            for name in workflow.POLICIES:
                policy = row["policies"][name]
                print(" ", name, "loss", f"{policy['observed']['loss']:.8g}",
                      "nominal gate failures", policy["nominal"]["failures"])
        print("Equal-outing mean joint minus rate percent",
              f"{result['equal_outing_mean_joint_minus_rate_percent']:.6g}")
        print("A negative joint-minus-rate percentage indicates lower joint loss")
        print("All nominal gates pass", result["all_nominal_gates_pass"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
