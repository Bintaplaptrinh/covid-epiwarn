import hashlib
import json

import pytest

from epiwarn.manifest import load_manifest, resolve_snapshot, validate_history


def test_registered_snapshot_validates_immutable_bytes(tmp_path):
    payload = b"country,date,new_cases\nExample,2021-01-01,2\n"
    record = {
        "version": "v1", "uri": None, "size_bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(), "source": "fixture",
    }
    manifest_data = {"schema_version": 1, "active_version": "v1", "snapshots": [record]}
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest_data), encoding="utf-8")
    raw = tmp_path / "v1" / "compact.csv"
    raw.parent.mkdir()
    raw.write_bytes(payload)
    manifest = load_manifest(path)
    assert resolve_snapshot(manifest, tmp_path)[0] == raw
    raw.write_bytes(payload.replace(b",2", b",3"))
    with pytest.raises(ValueError, match="SHA-256"):
        resolve_snapshot(manifest, tmp_path)
    changed = json.loads(json.dumps(manifest))
    changed["snapshots"][0]["sha256"] = "f" * 64
    with pytest.raises(ValueError, match="changed existing field"):
        validate_history(changed, manifest)
