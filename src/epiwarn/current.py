"""Create a dated current-issue forecast from a verified data snapshot.

Example: python -m epiwarn.current --data dataset/version/compact.csv
    --expected-sha256 HASH --data-version VERSION --output artifacts/current
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .backtest import REPORTING_LAG_DAYS
from .decision import intervention_decisions
from .evaluate import horizon_totals, summarize_totals
from .pipeline import (
    DEFAULT_DATA,
    DEFAULT_SHA256,
    PROJECT_ROOT,
    execute_eda,
    git_revision,
    source_fingerprint,
    write_json,
)
from .preprocess import prepare_fold
from .snapshot import read_panel, snapshot_digest


def _origin(value=None, now=None):
    current_time = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    if current_time.tz is None:
        raise ValueError("Current time must include a timezone")
    today = current_time.tz_convert("UTC").tz_localize(None).normalize()
    if value:
        origin = pd.Timestamp(value)
        if origin.tz is not None:
            raise ValueError("Origin must be an unzoned calendar date")
        origin = origin.normalize()
    else:
        last_completed_day = today - pd.Timedelta(days=1)
        origin = last_completed_day - pd.Timedelta(days=(last_completed_day.weekday() + 1) % 7)
    if origin >= today:
        raise ValueError("Origin must be a completed UTC calendar date")
    return origin


def run_current(
    data_path,
    expected_sha256,
    data_version,
    output,
    origin=None,
    draws=1000,
    tune=1000,
    seed=42,
    manifest=PROJECT_ROOT / "dataset/manifest.json",
):
    """Produce current predictions and scenario decisions or an abstention.

    Inputs use the selected source snapshot, while output truth remains pending.
    The data version is an explicit manifest ID supplied by the caller.
    """
    if not data_version or data_version in (".", "..") or any(
        char in data_version for char in ("/", "\\")
    ):
        raise ValueError("Data version must be a nonempty path-safe identifier")
    if draws < 1 or tune < 1:
        raise ValueError("draws and tune must be positive")
    data_path = Path(data_path).resolve()
    output = Path(output).resolve()
    manifest_data = json.loads(Path(manifest).read_text(encoding="utf-8"))
    registered = [
        item for item in manifest_data.get("snapshots", [])
        if item.get("version") == data_version
    ]
    if len(registered) != 1:
        raise ValueError("Data version must identify exactly one registered snapshot")
    record = registered[0]
    if record.get("sha256", "").lower() != expected_sha256.lower():
        raise ValueError("Expected SHA-256 differs from the registered data version")
    if data_path.stat().st_size != record.get("size_bytes"):
        raise ValueError("Data size differs from the registered data version")
    actual = snapshot_digest(data_path)
    if actual != expected_sha256.lower():
        raise ValueError("Data SHA-256 does not match the expected snapshot")
    run_time = datetime.now(timezone.utc)
    origin = _origin(origin, now=run_time)
    latest_origin = _origin(now=run_time)
    cutoff = origin - pd.Timedelta(days=REPORTING_LAG_DAYS)
    identity = {
        "data_version": data_version,
        "data_sha256": actual,
        "source_sha256": source_fingerprint(),
        "origin": origin.date().isoformat(),
        "cutoff": cutoff.date().isoformat(),
        "draws": int(draws),
        "tune": int(tune),
        "chains": 4,
        "seed": int(seed),
    }
    output.mkdir(parents=True, exist_ok=True)
    identity_path = output / "identity.json"
    if identity_path.exists():
        previous = json.loads(identity_path.read_text(encoding="utf-8"))
        if previous != identity:
            raise ValueError("Output directory belongs to a different run")
    else:
        write_json(identity_path, identity)

    # Each version receives raw inspection before a modelling panel is built.
    # A prior successful EDA from this exact run can be reused on a retry.
    if not (output / "eda.html").exists():
        execute_eda(data_path, actual, output)
    panel = read_panel(data_path, expected_sha256=actual)
    if panel.empty:
        raise ValueError("Snapshot has no country or territory series")
    fold = prepare_fold(panel, origin)
    ledger = fold.ledger.copy()
    available = panel.loc[panel["date"] <= cutoff]
    valid = available.loc[available["valid_count"]]
    positive = valid.loc[valid["new_cases"] > 0]
    for field, rows in (("last_source_date", available), ("last_valid_date", valid),
                        ("last_positive_date", positive)):
        latest = rows.groupby("code")["date"].max().dt.strftime("%Y-%m-%d")
        ledger[field] = ledger["code"].map(latest)
    ledger["data_version"] = data_version
    ledger["run_id"] = output.name
    ledger.to_csv(output / "eligibility.csv", index=False)

    fit = None
    paths = None
    diagnostics = {"healthy": False, "reason": "no_eligible_regions"}
    if fold.issue_regions:
        from .baseline import fit_model, simulate_paths

        fit = fit_model(fold, draws=draws, tune=tune, chains=4, seed=seed)
        diagnostics = fit.diagnostics
        paths = simulate_paths(fit, fold, seed=seed + 100_000)
        posterior = {
            name: np.asarray(fit.idata.posterior[name])
            for name in ("alpha", "beta", "tau", "u")
        }
        posterior_dir = output / "posterior"
        posterior_dir.mkdir(exist_ok=True)
        np.savez_compressed(
            posterior_dir / f"{origin.date().isoformat()}.npz",
            paths=paths,
            issue_regions=np.asarray(fold.issue_regions),
            fit_regions=np.asarray(fold.fit_regions),
            **posterior,
        )

    forecasts = []
    decisions = []
    for entry in ledger.to_dict(orient="records"):
        code = entry["code"]
        for horizon in (7, 14):
            status = entry["status"]
            if code in fold.issue_regions:
                status = "issued" if diagnostics["healthy"] else "diagnostic_unhealthy"
            row = {
                "run_id": output.name,
                "data_version": data_version,
                "model": "hierarchical_poisson",
                "country_code": code,
                "country": entry["country"],
                "origin": origin.date().isoformat(),
                "cutoff": cutoff.date().isoformat(),
                "target_start": (origin + pd.Timedelta(days=1)).date().isoformat(),
                "target_end": (origin + pd.Timedelta(days=horizon)).date().isoformat(),
                "horizon": horizon,
                "population": entry["population"],
                "unit": "reported cases",
                "status": status,
                "truth_status": "pending",
            }
            if code in fold.issue_regions:
                index = fold.issue_regions.index(code)
                totals = horizon_totals(paths[:, index, :], horizon)
                row.update(summarize_totals(totals))
                for action in intervention_decisions(
                    totals, entry["population"], horizon
                ).to_dict(orient="records"):
                    decisions.append({**row, **action})
            forecasts.append(row)

    forecast_frame = pd.DataFrame(forecasts)
    forecast_frame.to_csv(output / "forecasts.csv", index=False)
    decision_columns = [
        "run_id", "data_version", "country_code", "country", "origin",
        "target_start", "target_end", "horizon", "status", "action",
        "effectiveness", "cost_per_100k_per_7_days", "cost_multiplier",
        "expected_utility", "utility_lower_95", "utility_upper_95", "selected",
        "utility_unit",
    ]
    decision_frame = pd.DataFrame(decisions, columns=decision_columns)
    decision_frame.to_csv(output / "decisions.csv", index=False)
    gate_errors = []
    if origin != latest_origin:
        gate_errors.append("Historical issue replays cannot be promoted as the current issue.")
    if not fold.issue_regions:
        gate_errors.append("No countries met the current-issue eligibility rules.")
    elif not diagnostics.get("healthy", False):
        gate_errors.append("At least one required sampling diagnostic failed.")
    if set(ledger["code"]) != set(panel.attrs["countries"]) or len(forecast_frame) != 2 * len(ledger):
        gate_errors.append("The country ledger or horizon rows are incomplete.")
    if fold.issue_regions:
        if paths.shape[1:] != (len(fold.issue_regions), 21) or not np.isfinite(paths).all() or (paths < 0).any():
            gate_errors.append("Posterior path shape or count values failed validation.")
        issued = forecast_frame[forecast_frame["country_code"].isin(fold.issue_regions)]
        interval_columns = ["lower_95", "lower_80", "lower_50", "median", "upper_50", "upper_80", "upper_95"]
        quantiles = issued[interval_columns].to_numpy(dtype=float)
        if len(issued) != 2 * len(fold.issue_regions) or not np.isfinite(quantiles).all() or (np.diff(quantiles, axis=1) < 0).any():
            gate_errors.append("Forecast summaries are missing or have unordered quantiles.")
        expected_decisions = len(fold.issue_regions) * 2 * 3 * 3
        grouped_actions = decision_frame.groupby(["country_code", "horizon", "cost_multiplier"])
        selected_per_scenario = grouped_actions["selected"].sum()
        if (
            len(decision_frame) != expected_decisions
            or len(selected_per_scenario) != len(fold.issue_regions) * 2 * 3
            or not selected_per_scenario.eq(1).all()
        ):
            gate_errors.append("Decision rows or selected actions are incomplete.")
        posterior_path = output / "posterior" / f"{origin.date().isoformat()}.npz"
        if not posterior_path.is_file() or posterior_path.stat().st_size == 0:
            gate_errors.append("The posterior artifact is missing.")
    release_reason = " ".join(gate_errors) if gate_errors else (
        "Current issue passed its checks. Overall promotion also requires the research baseline gate."
    )
    metadata = {
        **identity,
        "run_id": output.name,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_revision": git_revision(),
        "study_start": panel["date"].min().date().isoformat(),
        "snapshot_end": panel["date"].max().date().isoformat(),
        "country_series": len(ledger),
        "model": "hierarchical_poisson",
        "kind": "current_issue" if origin == latest_origin else "historical_issue_replay",
        "truth_status": "pending",
        "reporting_embargo_days": REPORTING_LAG_DAYS,
        "eligible_countries": fold.issue_regions,
        "diagnostics": diagnostics,
        "release_gate": "hold" if gate_errors else "pass",
        "release_gate_reason": release_reason,
    }
    write_json(output / "run.json", metadata)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--expected-sha256", default=DEFAULT_SHA256)
    parser.add_argument("--data-version", default="07dec20267")
    parser.add_argument("--manifest", default=str(PROJECT_ROOT / "dataset/manifest.json"))
    parser.add_argument("--origin", help="Explicit past or current issue date, YYYY-MM-DD")
    parser.add_argument("--output", default=str(PROJECT_ROOT / "artifacts/current"))
    parser.add_argument("--draws", type=int, default=1000)
    parser.add_argument("--tune", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    metadata = run_current(
        args.data, args.expected_sha256, args.data_version, args.output,
        origin=args.origin, draws=args.draws, tune=args.tune, seed=args.seed,
        manifest=args.manifest,
    )
    print(
        f"Current issue {metadata['origin']}: "
        f"{len(metadata['eligible_countries'])} eligible countries. "
        f"Release gate {metadata['release_gate']}. Output: {args.output}",
        flush=True,
    )


if __name__ == "__main__":
    main()
