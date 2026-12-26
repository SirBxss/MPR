"""Select and score an a2 model roster on the pinned development benchmark."""

import argparse
from pathlib import Path

from ..workflows import a2_model_roster as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="phase", required=True)
    for phase in ("select", "evaluate"):
        command = phases.add_parser(phase)
        for name in ("source", "project", "output", "experiment", "selection-zip", "flow-zip", "stage2-directory",
                     "qualification-zip"):
            command.add_argument("--" + name, type=Path, required=True)
        for name in ("expected-tree", "expected-runtime", "experiment-sha256", "archive-set-sha256",
                     "selection-sha256", "stage1-landscape-sha256", "stage1-evaluation-sha256",
                     "stage2-sha256", "stage2-evaluation-sha256", "qualification-sha256"):
            command.add_argument("--" + name, required=True)
        if phase == "evaluate":
            command.add_argument("--choice-sha256", required=True)

    args = vars(parser.parse_args(argv))
    phase = args.pop("phase")
    report = workflow.select(**args) if phase == "select" else workflow.evaluate(**args)
    print(report["status"])
    print("Scope", report["scope"])
    if phase == "select":
        print("Common contexts", report["contexts"], "frames", report["frames"],
              "nominal-gated candidates", len(report["catalogue"]))
    for arm, entry in report["roster"].items():
        if arm in report.get("selections", {}):
            chosen = report["selections"][arm]
            print(arm, "candidate", chosen["candidate"], "32/64 agree", chosen["prefix_agrees"])
        elif arm in report.get("scores", {}):
            score = report["scores"][arm]
            compared = score["common_bank_minus_intact_selection"]
            print(arm, "weights", [round(x, 6) for x in score["weights"]],
                  "loss", round(compared["loss"], 6), "delta vs intact windows", round(compared["loss_difference"], 6),
                  "paired MC SE", round(compared["paired_mc_standard_error"], 6), compared["two_mc_se_band_comparison"],
                  "nominal failures", score["native_nominal"]["failures"])
        else:
            print(arm, entry["status"], entry.get("reason", entry.get("qualification", {}).get("reasons", "")))
    print("Wall seconds", round(report["seconds"], 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
