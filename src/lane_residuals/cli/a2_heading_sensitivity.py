"""Compare heading-cost sensitivity on the frozen development panel using synthetic laws."""

import argparse
from pathlib import Path

from ..workflows import a2_heading_sensitivity as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("source", "project", "experiment", "output", "exposure-receipt", "choices-receipt"):
        parser.add_argument("--" + option, type=Path, required=True)
    for option in ("experiment-sha256", "archive-set-sha256", "expected-tree", "expected-runtime",
                   "exposure-sha256", "choices-sha256"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--previous-receipt", type=Path)
    parser.add_argument("--previous-sha256")
    args = vars(parser.parse_args(argv))
    if (args["previous_receipt"] is None) != (args["previous_sha256"] is None):
        parser.error("--previous-receipt and --previous-sha256 must be supplied together")
    report = workflow.preflight(**args)
    result = report["screen"]
    print(report["status"])
    print("Private receipt", args["output"] / workflow.RECEIPT)
    print("Common contexts", result["context_count"], "fixed rate weight", report["fixed_curvature_rate_weight"])
    weights = {row["candidate"]: row["heading_weight"] for row in result["candidates"]}
    for row in result["candidates"]:
        print("Heading weight", row["heading_weight"], "nominal gate failures", row["nominal_gate_failures"])
    if "nominal_only_boundary" in result:
        row = result["nominal_only_boundary"]
        print("Nominal-only boundary", row["heading_weight"], "maximum passive ratio",
              max(max(values) for values in row["probe_tracking_fraction_of_passive"]),
              "nominal gate failures", row["nominal_gate_failures"])
    for row in result["synthetic_covariance_probes"]:
        print("RMS m", row["sigma_m"], "rho per frame", row["rho"], "choice", weights[row["choice"]],
              "within 2%", [weights[i] for i in row["near_optimal_candidates"]])
    print("Equal-RMS temporal contrasts passing", [row["rms_m"] for row in result["equal_rms_temporal_contrasts"]
                                                     if row["passes"]])
    print("Stop reasons", result["stop_reasons"])
    return 0 if report["status"] == workflow.READY else 3


if __name__ == "__main__":
    raise SystemExit(main())
