"""Find development exposure in the project using metadata only."""

import os
from pathlib import Path
import stat

from ..domain import numeric_export as numeric
from ..domain.artifact_registry import MAX_EVENTS, digest, require
from . import artifact_registry as registry
from .numeric_export_inputs import read_bytes


def _files(root: Path, *, required: bool = False, name: str | None = None) -> list[Path]:
    if not os.path.lexists(root) and not required:
        return []
    require(root.is_dir() and root.resolve() == root, "successor_exposure_real_directory_required")

    def fail(error):
        raise error

    matches = []
    for path, folders, files in os.walk(root, followlinks=False, onerror=fail):
        directory = Path(path)
        require(not any((directory / folder).is_symlink() for folder in folders),
                "successor_exposure_symlink_directory")
        for filename in files:
            if name is None or filename == name:
                item = directory / filename
                require(stat.S_ISREG(item.lstat().st_mode), "successor_exposure_regular_metadata")
                matches.append(item)
                require(len(matches) <= MAX_EVENTS, "successor_project_history_limit")
    return sorted(matches)


def exposure_snapshot(project: Path, latest: dict, candidates: set, store: registry.ObjectStore) -> dict:
    """Check all scannable project exposure sources without decoding outcome arrays."""
    inherited = {registry.canonical(event) for event in latest["events"]}
    roots = (
        (project / "data/catalog/private", True, "registry.json"),
        (project / "config/private", True, None),
        (project / "outputs", False, "numeric_export.json"),
        (project / "data/derived", False, "numeric_export.json"),
    )
    def inventory():
        return [_files(root, required=required, name=name) for root, required, name in roots]

    snapshots, configurations, output_reports, derived_reports = initial = inventory()
    for path in snapshots:
        snapshot = registry.decode(store.objects[store.add(path)])
        require(snapshot["contract_revision"] == registry.policy.REVISION
                and all(registry.canonical(event) in inherited for event in snapshot["events"]),
                "successor_original_experiment_omits_current_registry_history")
    adopted = []
    for path in configurations:
        require(path.suffix.lower() not in (".mcap", ".zst", ".npz", ".npy", ".pt", ".zip"),
                "successor_exposure_payload_in_configuration")
        raw, state = read_bytes(path, numeric.MAX_SUMMARY_BYTES)
        pin = store.watch(path, raw, state)
        expected = path.suffix.lower() == ".json" or path.name.startswith("numeric_export_authorization_")
        if not (expected or raw.lstrip().startswith((b"{", b"[", b"\xef\xbb\xbf"))):
            continue
        value = registry.decode(raw.removeprefix(b"\xef\xbb\xbf"))
        is_authorization = type(value) is dict and (value.get("purpose") == numeric.AUTHORIZATION_PURPOSE
            or value.get("contract_revision") == numeric.AUTHORIZATION_REVISION)
        if (is_authorization or path.name.startswith("numeric_export_authorization_")) and registry.authorization(value):
            require(not candidates.intersection(value["authorized_raw_sha256"]), "successor_pending_development_authorization")
            adopted.append(pin)
    for path in output_reports + derived_reports:
        value = registry.decode(store.objects[store.add(path)])
        require(value["contract_revision"] == numeric.REVISION and value["purpose"] == numeric.PURPOSE
                and value["status"] in ("complete", "inconclusive"), "successor_numeric_export_metadata")
        raws = {digest(row["raw_sha256"]) for row in value["recordings"]}
        # An inconclusive v0.19 export may have been authorized and opened raw
        # records even though it never published residual arrays.
        require(not candidates.intersection(raws), "successor_existing_development_export")
    store.unchanged()
    require(initial == inventory(), "successor_project_history_set_changed")
    return {"registry_snapshots_checked": len(snapshots), "configuration_files_checked": len(configurations),
            "numeric_export_reports_checked": len(output_reports) + len(derived_reports),
            "adopted_authorization_sha256": sorted(set(adopted))}
