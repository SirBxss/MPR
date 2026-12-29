"""Inspect, lock or verify the evaluation-only successor cohort from count receipts."""

import argparse
from pathlib import Path
import subprocess
import sys
from zipfile import BadZipFile

from ..io.a2_successor_holdout import EvidencePaths, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("inspect", "lock", "verify"))
    for arg in ("project", "source", "experiment", "budget-plan", "consumed-claim", "consumed-manifest", "screen", "owner-request"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    for arg in ("request-sha256", "expected-tree", "expected-runtime"):
        parser.add_argument(f"--{arg}", required=True)
    args = vars(parser.parse_args(argv))
    paths = EvidencePaths(**{name: args.pop(name) for name in EvidencePaths.__dataclass_fields__})
    try:
        report = run(paths=paths, **args)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.CalledProcessError) as error:
        print(f"Successor holdout stopped: {error}", file=sys.stderr)
        return 2
    print(report.pop("status"))
    for name, value in report.items():
        if value is not None:
            print(f"{name} = {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
