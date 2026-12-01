"""Screen a synthetic persistent-deviation buffer decision on frozen development metadata."""

import argparse
from pathlib import Path

from ..workflows import a2_persistent_deviation as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("source", "project", "experiment", "output", "exposure-receipt", "heading-receipt"):
        parser.add_argument("--" + option, type=Path, required=True)
    for option in ("experiment-sha256", "archive-set-sha256", "expected-tree", "expected-runtime",
                   "exposure-sha256", "heading-sha256"):
        parser.add_argument("--" + option, required=True)
    args = vars(parser.parse_args(argv))
    result = workflow.preflight(**args)
    report = result["report"]
    print(result["status"])
    print("Private receipt", args["output"] / workflow.RECEIPT)
    print("Matched context support", report["supported_contexts"], "of", report["common_contexts"],
          [row["supported_contexts"] for row in report["coverage_by_outing"]])
    if report["probes"]:
        print("Simultaneous Monte Carlo half-width", report["simultaneous_mc_half_width"])
    for row in report["probes"]:
        print("RMS m", row["rms_m"], "rho per frame", row["rho"], row["status"],
              "selected buffer m", row["selected_buffer_m"],
              "risks by grid", [round(cell["probability"], 5) for cell in row["risk_by_buffer"]])
    print("RMS with distinct resolved buffers", [row["rms_m"] for row in report["contrasts"]
                                                  if row["different_resolved_buffers"]])
    print("Stop reasons", report["stop_reasons"])
    return 0 if result["status"] == workflow.READY else 3


if __name__ == "__main__":
    raise SystemExit(main())
