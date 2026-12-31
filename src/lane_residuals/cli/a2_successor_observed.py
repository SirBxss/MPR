"""Prepare, capture or score the prospectively locked successor outings."""

import argparse
from pathlib import Path
import subprocess
import sys
from zipfile import BadZipFile

from ..workflows.a2_successor_observed import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "capture", "score"))
    for arg in ("project", "study", "original", "screen-path", "output"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    for arg in ("expected-tree", "expected-runtime", "cohort", "lock", "holdout-plan", "choices", "selection-plan"):
        parser.add_argument(f"--{arg}", required=True)
    for arg in ("approved-plan", "custody-pin", "manifest-pin"):
        parser.add_argument(f"--{arg}")
    parser.add_argument("--custody", type=Path)
    args = vars(parser.parse_args(argv))
    pins = {key: args.pop(key) for key in ("cohort", "lock", "holdout_plan", "choices", "selection_plan")}
    if args["action"] != "plan" and not args["approved_plan"]:
        parser.error("Provide the approved plan digest for capture or score.")
    if args["action"] == "capture" and not (args["custody"] and args["custody_pin"]):
        parser.error("Provide the completed custody statement and its digest.")
    if args["action"] == "score" and not args["manifest_pin"]:
        parser.error("Provide the captured manifest digest.")
    try:
        report = run(pins=pins, **args)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.CalledProcessError) as error:
        print(f"Successor observed workflow stopped: {error}", file=sys.stderr)
        return 2
    print(report.pop("status"))
    for key, value in report.items():
        print(f"{key} = {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
