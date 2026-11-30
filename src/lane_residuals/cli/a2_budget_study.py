"""Select fixed steering-rate weights, then audit sealed choices on development data."""

import argparse
from pathlib import Path

from ..domain import a2_budget_pilot as pilot, a2_budget_study as study
from ..workflows import a2_budget_study as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("select", "audit"))
    for option in ("source", "project", "experiment", "output", "exposure-receipt"):
        parser.add_argument("--" + option, type=Path, required=True)
    for option in ("experiment-sha256", "archive-set-sha256", "expected-tree", "expected-runtime", "exposure-sha256"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--choices-sha256")
    args = vars(parser.parse_args(argv))
    stage, pin = args.pop("stage"), args.pop("choices_sha256")
    if (stage == "audit") != (pin is not None):
        parser.error("--choices-sha256 is required for audit only")
    if stage == "select":
        selected = workflow.select(**args)
        print(selected["status"])
        print("Selection seconds", round(selected["selection_wall_seconds"], 2))
        for budget in pilot.BUDGETS:
            rows = [row for row in selected["subsets"] if row["budget"] == budget]
            replay = [row["empirical_replay"]["macro_probability_realized"] for row in rows]
            print("Budget", budget, "realized macro replay range", min(replay), "to", max(replay))
            for arm in pilot.ARMS:
                weights = [study.CONFIGS[row["choices"][arm]["candidate"]].weight_curvature_rate
                           for row in rows if row["choices"][arm]["status"] == "selected"]
                print(" ", arm, {weight: weights.count(weight) for weight in sorted(set(weights))},
                      "missing", len(rows) - len(weights))
        return 0
    report = workflow.audit(choices_sha256=pin, **args)
    print(report["status"])
    print("Five-outing empirical audit loss", report["reference_five_outing_empirical_loss"],
          "nominal passes", report["reference_nominal_passes"])
    print("Full-budget same candidate", report["full_budget_same_candidate"])
    for budget, row in report["by_budget"].items():
        print("Budget", budget, "scored pairs", row["scored_pairs"], "of", row["attempted_pairs"],
              "training frame range", row["calibration_frame_range"],
              "same weight", row["matched_choices"], "AR minus empirical audit loss min/median/max",
              row["paired_loss_delta_min_median_max"])
        for arm, method in row["methods"].items():
            print(" ", arm, "within 2% and nominal passes", method["within_reference_band_and_nominal"],
                  "of", method["scored"], "32/64 agree", method["prefix_agreements"])
    print("Failed AR subset indices", report["failed_ar_subset_indices"])
    print("Audit seconds", round(report["audit_seconds"], 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
