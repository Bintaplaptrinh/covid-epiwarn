import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from epiwarn import baseline, current
from epiwarn.snapshot import COUNTRIES, snapshot_digest


def test_latest_completed_sunday_uses_utc_day_boundary():
    assert current._origin(now="2026-12-06T23:59:59Z") == pd.Timestamp("2026-11-29")
    assert current._origin(now="2026-12-07T00:00:00Z") == pd.Timestamp("2026-12-06")
    with pytest.raises(ValueError, match="completed UTC"):
        current._origin("2026-12-06", now="2026-12-06T12:00:00Z")


def test_replay_cannot_pass_current_issue_gate(tmp_path, monkeypatch):
    dates = pd.date_range("2021-01-01", "2022-07-10", freq="D")
    rows = pd.concat([
        pd.DataFrame({
            "country": name, "code": code, "date": dates,
            "new_cases": 10, "population": 1_000_000,
        })
        for code, name in COUNTRIES.items()
    ], ignore_index=True)
    data = tmp_path / "data.csv"
    rows.to_csv(data, index=False)
    digest = snapshot_digest(data)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "snapshots": [{
            "version": "test", "sha256": digest, "size_bytes": data.stat().st_size,
        }],
    }), encoding="utf-8")

    real_origin = current._origin
    monkeypatch.setattr(
        current, "_origin",
        lambda value=None, now=None: real_origin(value, now="2022-07-11T00:00:00Z"),
    )
    monkeypatch.setattr(current, "execute_eda", lambda *args: None)

    def fake_fit(fold, **kwargs):
        n_regions = len(fold.fit_regions)
        posterior = {
            "alpha": np.zeros((4, 2)), "beta": np.zeros((4, 2)),
            "tau": np.ones((4, 2)), "u": np.zeros((4, 2, n_regions)),
        }
        return SimpleNamespace(idata=SimpleNamespace(posterior=posterior), diagnostics={"healthy": True})

    monkeypatch.setattr(baseline, "fit_model", fake_fit)
    monkeypatch.setattr(
        baseline, "simulate_paths",
        lambda fit, fold, seed: np.ones((8, len(fold.issue_regions), 21), dtype=int),
    )
    replay = current.run_current(
        data, digest, "test", tmp_path / "replay", origin="2022-07-03", manifest=manifest,
    )
    assert replay["kind"] == "historical_issue_replay"
    assert replay["release_gate"] == "hold"
    assert "replays cannot be promoted" in replay["release_gate_reason"]

    latest = current.run_current(
        data, digest, "test", tmp_path / "latest", origin="2022-07-10", manifest=manifest,
    )
    assert latest["kind"] == "current_issue"
    assert latest["release_gate"] == "pass"
