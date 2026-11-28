"""Report empirical self-replay exposure and seal the development evaluation rows."""

import argparse
from pathlib import Path

from ..workflows import a2_replay_exposure as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("source", "project", "experiment", "output", "preflight", "rate-receipt",
                   "support-receipt", "evaluation-manifest"):
        parser.add_argument("--" + option, type=Path, required=True)
    for option in ("preflight-sha256", "rate-receipt-sha256", "support-receipt-sha256",
                   "evaluation-manifest-sha256", "experiment-sha256", "archive-set-sha256",
                   "expected-tree", "expected-runtime"):
        parser.add_argument("--" + option, required=True)
    args = vars(parser.parse_args(argv))
    report = workflow.preflight(**args)
    print(report["status"])
    print("Private receipt", args["output"] / workflow.RECEIPT)
    print("Common contexts", report["coverage"]["common_context_count"],
          "of", report["coverage"]["parent_context_count"])
    for budget in report["protocol"]["budgets"]:
        rows = [row for row in report["subset_exposure"] if row["budget"] == budget]
        values = [row["macro_probability"]["value"] for row in rows]
        print("Outing budget", budget, "subsets", len(rows), "macro replay probability range", min(values),
              "to", max(values), "max certain contexts", max(len(row["certain_context_indices"]) for row in rows))
    target = report["development_evaluation_target"]
    print("Previously consulted development audit", target["sequence_count"], "sequences", target["frame_count"],
          "frames", "disjoint from calibration", target["disjoint_from_every_calibration_subset"])
    print("Stop reasons", report["stop_reasons"])
    return 0 if report["status"] == workflow.READY else 3


if __name__ == "__main__":
    raise SystemExit(main())
