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
    parser.add_argument("--legacy-inventory", type=Path, help="Archived legacy mcap_inventory.csv")
    parser.add_argument("--expected-lock-sha256", help="Previously recorded lock digest, required for verify")
    args = vars(parser.parse_args(argv))
    paths = EvidencePaths(**{name: args.pop(name) for name in EvidencePaths.__dataclass_fields__})
    try:
        report = run(paths=paths, **args)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.CalledProcessError) as error:
        print(f"Successor holdout stopped: {error}", file=sys.stderr)
        return 2
    print(report.pop("status"))
    pending = report.pop("unresolved_session_pairs_private", None)
    for name, value in report.items():
        if value is not None:
            print(f"{name} = {value}")
    if pending is not None:
        print(f"Unresolved session pairs {len(pending)}")
        for pair in pending:
            left, right = (name[:8] if name.endswith("_artifacts") else name for name in pair["recordings"])
            gaps = ", ".join(f"{clock} {gap / 1e9:+.3f}s" for clock, gap in pair["signed_clock_gaps_ns"].items() if gap is not None)
            print(f"{left} / {right} | {pair['status']} | {gaps or 'no shared clock bounds'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
