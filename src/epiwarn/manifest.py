"""Resolve and verify an immutable data snapshot recorded in the Git manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlparse
from urllib.request import Request, urlopen


VERSION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
HASH_PATTERN = re.compile(r"^[a-f0-9]{64}$")


def load_manifest(path: Path) -> dict:
    """Validate format, version identifiers, and the active reference."""
    with path.open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("snapshots"), list):
        raise ValueError("Expected a version 1 manifest with a snapshots list")
    versions = set()
    for record in manifest["snapshots"]:
        if not isinstance(record, dict):
            raise ValueError("Every snapshot must be an object")
        version = record.get("version")
        if not isinstance(version, str) or not VERSION_PATTERN.fullmatch(version) or version in {".", ".."}:
            raise ValueError(f"Invalid snapshot version: {version!r}")
        if version in versions:
            raise ValueError(f"Duplicate snapshot version: {version}")
        versions.add(version)
        digest = record.get("sha256")
        if not isinstance(digest, str) or not HASH_PATTERN.fullmatch(digest):
            raise ValueError(f"Invalid SHA-256 for {version}")
        size = record.get("size_bytes")
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            raise ValueError(f"Invalid byte size for {version}")
        if not isinstance(record.get("source"), str) or not record["source"].strip():
            raise ValueError(f"Missing source description for {version}")
        uri = record.get("uri")
        if uri is not None:
            if not isinstance(uri, str):
                raise ValueError(f"Invalid URI for {version}")
            parsed = urlparse(uri)
            if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
                raise ValueError(f"Snapshot {version} requires a credential-free HTTPS URI")
    if manifest.get("active_version") not in versions:
        raise ValueError("active_version must reference exactly one snapshot")
    return manifest


def validate_history(current: dict, previous: dict) -> None:
    """Keep existing records and bytes stable, allowing an unset URI to be registered."""
    records = {item["version"]: item for item in current["snapshots"]}
    for old in previous["snapshots"]:
        updated = records.get(old["version"])
        if updated is None:
            raise ValueError(f"Snapshot {old['version']} was removed")
        for field, old_value in old.items():
            if field == "uri" and old_value is None and updated.get(field) is not None:
                continue
            if updated.get(field) != old_value:
                raise ValueError(f"Snapshot {old['version']} changed existing field {field}")


def verify_file(path: Path, record: dict) -> None:
    if path.stat().st_size != record["size_bytes"]:
        raise ValueError(f"Snapshot {record['version']} has the wrong byte size")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != record["sha256"]:
        raise ValueError(f"Snapshot {record['version']} has the wrong SHA-256")


def resolve_snapshot(manifest: dict, dataset_dir: Path, version: str | None = None) -> tuple[Path, dict]:
    """Reuse verified local data or download to a temporary path and verify before publication."""
    selected = version or manifest["active_version"]
    record = next((item for item in manifest["snapshots"] if item["version"] == selected), None)
    if record is None:
        raise ValueError(f"Unknown snapshot version: {selected}")
    destination = dataset_dir / selected / "compact.csv"
    if destination.exists():
        verify_file(destination, record)
        return destination, record
    if not record.get("uri"):
        raise ValueError(
            f"Snapshot {selected} has no hosted URI. Register an immutable HTTPS object in dataset/manifest.json."
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".download-", delete=False) as out:
            temp_path = Path(out.name)
            request = Request(record["uri"], headers={"User-Agent": "covid-epiwarn/1.0"})
            with urlopen(request, timeout=120) as response:
                if urlparse(response.geturl()).scheme != "https":
                    raise ValueError("Snapshot redirect must remain HTTPS")
                while chunk := response.read(1024 * 1024):
                    out.write(chunk)
        verify_file(temp_path, record)
        os.replace(temp_path, destination)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return destination, record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("dataset/manifest.json"))
    parser.add_argument("--previous", type=Path, help="Validate append-only snapshot history")
    parser.add_argument("--version", help="Select a registered version instead of active_version")
    parser.add_argument("--resolve", action="store_true", help="Verify or download the selected CSV")
    args = parser.parse_args()
    manifest = load_manifest(args.manifest)
    if args.previous:
        validate_history(manifest, load_manifest(args.previous))
    if not args.resolve:
        print("Manifest is valid")
        return
    path, record = resolve_snapshot(manifest, args.manifest.parent, args.version)
    print(f"Verified snapshot {record['version']} at {path}")
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as stream:
            stream.write(f"data_path={path}\n")
            stream.write(f"sha256={record['sha256']}\n")
            stream.write(f"version={record['version']}\n")


if __name__ == "__main__":
    main()
