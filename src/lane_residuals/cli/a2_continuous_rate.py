"""Replay the a2 grids and compare continuous rate selection on independent draws."""

import argparse
from pathlib import Path

from ..workflows import a2_continuous_rate as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("select", "evaluate"))
    for name in ("source", "project", "experiment", "output", "selection-zip"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("experiment-sha256", "archive-set-sha256", "expected-tree", "expected-runtime", "selection-sha256"):
        parser.add_argument("--" + name, required=True)
    for name in ("flow-zip", "study-directory", "exposure-receipt"):
        parser.add_argument("--" + name, type=Path)
    for name in ("study-choices-sha256", "exposure-sha256", "choice-sha256"):
        parser.add_argument("--" + name)
    args = vars(parser.parse_args(argv))
    stage = args.pop("stage")
    pin = args.pop("choice_sha256")
    history = {key: args.pop(key) for key in ("study_directory", "study_choices_sha256",
                                               "exposure_receipt", "exposure_sha256")}
    if stage == "select":
        if pin or any(value is None for value in history.values()):
            parser.error("select requires the prior study and exposure receipts")
        report = workflow.select(**args, **history)
        print(report["status"])
        landscape = report["landscape"]
        print("Feasible weight intervals", [[2 ** x for x in interval]
                                            for interval in landscape["feasible_log2_intervals"]])
        for arm, rows in landscape["curves"].items():
            row = rows["total"]
            grid, continuous = row["grid_log2"], row["continuous_log2"]
            print(arm, "grid", None if grid is None else 2 ** grid,
                  "continuous", None if continuous is None else 2 ** continuous,
                  "interior basin brackets", len(row["local_minima"]),
                  "flat regions", len(row["flat_log2_regions"]))
        return 0 if report["status"] == workflow.FROZEN else 2
    if pin is None or any(value is not None for value in history.values()):
        parser.error("evaluate requires the external --choice-sha256 seal")
    report = workflow.evaluate(choice_sha256=pin, **args)
    print(report["status"])
    for arm, row in report["comparisons"].items():
        print(arm, "fresh-draw continuous minus grid", row["continuous_minus_grid_loss"],
              "paired MC standard error", row["paired_monte_carlo_standard_error"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
