"""Map the joint a2 weight landscape and evaluate externally sealed policies."""

import argparse
from pathlib import Path

from ..workflows import a2_joint_weights as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="phase", required=True)
    for phase in ("select", "evaluate"):
        sub = phases.add_parser(phase)
        for name in ("source", "project", "experiment", "output", "selection-zip", "stage1-directory"):
            sub.add_argument("--" + name, type=Path, required=True)
        for name in ("experiment-sha256", "archive-set-sha256", "expected-tree", "expected-runtime",
                     "selection-sha256", "stage1-landscape-sha256"):
            sub.add_argument("--" + name, required=True)
        sub.add_argument("--flow-zip", type=Path)
        if phase == "evaluate":
            sub.add_argument("--choice-sha256", required=True)
            sub.add_argument("--stage1-evaluation-sha256", required=True)
    args = vars(parser.parse_args(argv))
    phase = args.pop("phase")
    report = workflow.select(**args) if phase == "select" else workflow.evaluate(**args)
    print(report["status"])
    print("Scope", report["scope"])
    if phase == "select":
        landscape = report["landscape"]
        print("Common contexts", report["training_contexts"], "frames", report["training_frames"])
        print("Mesh", [len(axis) for axis in landscape["axes_log2"]],
              "sampled feasible components", len(landscape["feasible_components"]),
              "refined feasible transitions", len(landscape["observed_feasible_transitions"]))
        for arm, row in landscape["choices"].items():
            nearby = sorted({reason for point in row["nearby_nominal_failure_probes"] for reason in point["failures"]})
            print(arm, "weights", row["weights"], "position", row["position"],
                  "active nominal gates", row["active_nominal_gates"],
                  "nearby nominal failures", nearby, "box edges", row["declared_box_edges"],
                  "resolution flags", row["resolution_flags"],
                  "in-sample selection gain over Stage 1", row["training_improvement_over_stage1"])
    else:
        for arm, row in report["comparisons"].items():
            own = row["own_law_joint_minus_stage1"]
            common = row["window_law_joint_minus_window_selection"]
            print(arm, "own bank joint minus Stage 1", round(own["loss_difference"], 6),
                  "MC SE", round(own["paired_mc_standard_error"], 6),
                  "common bank minus window-selected", round(common["loss_difference"], 6),
                  common["two_mc_se_band_comparison"])
    print("Wall seconds", round(report["seconds"], 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
