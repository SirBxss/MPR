"""Use the published successor roles at the project development boundaries."""

import os
from pathlib import Path

from ..domain.artifact_registry import digest, require

LOCATION = Path("data/catalog/private/a2_successor_holdouts")


def reserved_raws(project: Path) -> set[str]:
    """Replay published reservations using only private lock metadata."""
    root = Path(project).resolve() / LOCATION
    if not os.path.lexists(root):
        return set()
    from . import a2_successor_holdout as holdout, artifact_registry as registry

    require(root.is_dir() and root.resolve() == root, "successor_reservation_directory")
    directories, ledgers = set(), set()
    for path in root.iterdir():
        if path.suffix == ".sha256":
            ledgers.add(digest(path.stem))
        else:
            directories.add(digest(path.name))
    require(directories == ledgers, "successor_reservation_publication_incomplete")
    reserved = set()
    for cohort in sorted(directories):
        lock_raw = holdout._private_bytes(root / cohort / holdout.LOCK)
        lock = registry.decode(lock_raw)
        plan = holdout.published_plan(project, cohort, registry.sha(lock_raw), lock["plan_sha256"])
        for outing in plan["outings"]:
            raw = digest(outing["raw_sha256"])
            require(outing["cohort_role"] == "final_test" and raw == outing["capture_identity"]["raw_sha256"],
                    "successor_reservation_recording_binding")
            reserved.add(raw)
    return reserved


def reserved_for_paths(*paths: Path) -> set[str]:
    """Find relevant project reservations for direct numeric export paths."""
    projects = set()
    for path in paths:
        current = Path(path).expanduser().resolve()
        projects.update(parent for parent in (current, *current.parents) if os.path.lexists(parent / LOCATION))
    return set().union(*(reserved_raws(project) for project in projects))
