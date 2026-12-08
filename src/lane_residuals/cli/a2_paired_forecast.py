"""Freeze paired-loss forecasts and score them against the sealed development audit."""

import argparse
from pathlib import Path

from ..domain import a2_budget_pilot as pilot
from ..workflows import a2_paired_forecast as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("forecast", "score"))
    for option in ("source", "project", "experiment", "output", "study-directory", "exposure-receipt"):
        parser.add_argument("--" + option, type=Path, required=True)
    for option in ("experiment-sha256", "archive-set-sha256", "expected-tree", "expected-runtime",
                   "exposure-sha256", "choices-sha256"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--forecasts-sha256")
    parser.add_argument("--prior-audit-sha256")
    args = vars(parser.parse_args(argv))
    stage = args.pop("stage")
    forecast_pin = args.pop("forecasts_sha256")
    audit_pin = args.pop("prior_audit_sha256")
    if stage == "forecast":
        if forecast_pin is not None or audit_pin is not None:
            parser.error("forecast accepts neither an outcome seal nor a forecast seal")
        report = workflow.forecast(**args)
        print(report["status"])
        print("Shared steering-rate weight", report["plan"]["rate_weight"])
        print("Matched sequences", len(report["contexts"]), "of", report["plan"]["target"]["sequence_count"])
        return 0 if report["status"] == workflow.FROZEN else 3

    if not forecast_pin or not audit_pin:
        parser.error("score requires both --forecasts-sha256 and --prior-audit-sha256")
    report = workflow.score(forecasts_sha256=forecast_pin, prior_audit_sha256=audit_pin, **args)
    print(report["status"])
    print("Matched sequences", report["matched_sequences"], "of", report["plan"]["target"]["sequence_count"],
          "frames", report["matched_frames"])
    for draws in (pilot.DRAWS, pilot.PREFIX):
        scores = report["scores"][str(draws)]
        for method in pilot.ARMS:
            metrics = scores["methods"][method]["loss"]
            print(draws, "draws", method, "mean", round(metrics["forecast_mean"], 6),
                  "observed", round(metrics["observed_mean"], 6),
                  "bias", round(metrics["mean_bias"], 6), "CRPS", round(metrics["crps"], 6))
        print(draws, "draws AR minus empirical CRPS", round(scores["ar_minus_empirical_crps"]["loss"], 6))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
