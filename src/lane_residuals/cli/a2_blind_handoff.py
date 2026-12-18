"""Prepare the two private held-out archives for matched-budget run_002."""

import argparse
from pathlib import Path

from ..workflows import a2_blind_handoff as handoff


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "export"):
        command = phases.add_parser(action)
        for field in ("project", "source", "selection", "experiment-directory", "output"):
            command.add_argument("--" + field, type=Path, required=True)
        for field in ("experiment-pin", "expected-tree", "expected-runtime"):
            command.add_argument("--" + field, required=True)
        command.add_argument("--registry-directory", action="append", default=[], type=Path, dest="registry_directories")
        if action == "export":
            command.add_argument("--approved-plan-sha256", required=True,
                                 help="Digest of the plan approved for independent blind custody")
    args = vars(parser.parse_args(argv))
    digest = handoff.run(**args)
    if args["action"] == "plan":
        print("a2_blind_export_plan_ready")
        print("Locked outings", len(handoff.OUTINGS))
        print("Plan SHA-256", digest)
    else:
        print("a2_blind_archive_handoff_ready")
        print("Manifest SHA-256", digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
