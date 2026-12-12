"""Run the matched labelled-outing budget test and its separate development diagnostic."""

import argparse
from collections import Counter
from pathlib import Path

from ..domain.a2_joint_dynamics import native_config
from ..workflows import a2_matched_budget as workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="phase", required=True)
    pin_paths = ("selection-zip", "stage2-directory")
    pin_digests = ("selection-sha256", "stage2-sha256", "stage2-evaluation-sha256")
    for phase in ("inspect-held", "select", "evaluate", "diagnose"):
        cmd = phases.add_parser(phase)
        for name in ("source", "project", "experiment", "output", *pin_paths):
            cmd.add_argument("--" + name, type=Path, required=True)
        for name in ("expected-tree", "expected-runtime", "archive-set-sha256", "experiment-sha256", *pin_digests):
            cmd.add_argument("--" + name, required=True)
        cmd.add_argument("--held-cohort-sha256")
        if phase in ("inspect-held", "select", "evaluate"):
            cmd.add_argument("--held-cohort", type=Path)
        if phase in ("evaluate", "diagnose"):
            cmd.add_argument("--choice-sha256", required=True)
        if phase == "evaluate":
            cmd.add_argument("--held-manifest", type=Path, required=True)
            cmd.add_argument("--held-manifest-sha256", required=True)
    args = vars(parser.parse_args(argv))
    phase = args.pop("phase")
    pins = {name.replace("-", "_"): args.pop(name.replace("-", "_"))
            for name in (*pin_paths, *pin_digests, "held-cohort-sha256")}
    action = {"inspect-held": workflow.inspect_held, "select": workflow.select, "evaluate": workflow.evaluate,
              "diagnose": workflow.diagnose}[phase]
    report = action(pins=pins, **args)
    print(report["status"])
    if phase == "inspect-held":
        print("Locked held outings", report["held_outings"], "inference minimum", report["minimum_outings_for_inference"])
        print("Held cohort SHA-256", report["cohort_sha256"])
        print("Reporting mode", report["reporting_mode"])
        print("Original experiment registry SHA-256", report["experiment_registry_sha256"])
    elif phase == "select":
        print("Completed subsets", len(report["trials"]), "native-checked choices", report["native_choice_parity"]["choices_checked"])
        for size in report["protocol"]["budget_sizes"]:
            rows = [row for row in report["trials"] if row["budget"] == size]
            for arm in report["protocol"]["arms"]:
                choices = [row["choices"][arm] for row in rows if row["choices"][arm]["status"] == "selected"]
                settings = [native_config(tuple(row["coordinates"])) for row in choices]
                counts = Counter((c.weight_curvature, c.weight_curvature_rate) for c in settings)
                print("Budget", size, arm, "selected weights", dict(counts), "missing", len(rows) - len(choices),
                      "32/64 agree", sum(row["prefix_agrees"] for row in choices))
        print("Catalogue scoring seconds", round(report["catalogue_scoring_seconds"], 2))
    elif phase == "evaluate":
        print("Held outings", report["comparisons"]["outings"])
        print("Checked exposure registry SHA-256", report["exposure_registry"]["checked_registry_sha256"])
        for size, summary in report["comparisons"]["budgets"].items():
            print("Budget", size, "relative data efficiency supported", summary["relative_data_efficiency_supported"])
            for arm, result in summary["methods"].items():
                print(arm, result.get("mean_relative_difference"), result.get("interval"), result["decision"],
                      "non-inferiority met", result["non_inferior"])
    else:
        gaps = report["result"]["frame_empirical_policy_minus_window_policy"]
        print("Frame-policy minus window-policy loss on intact development windows", gaps["empirical_windows"])
        print("Same contrast on shuffled windows by seed", {name: gap for name, gap in gaps.items() if name.startswith("shuffle_")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
