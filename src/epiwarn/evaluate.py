"""Posterior forecast summaries and retrospective evaluation."""

from __future__ import annotations

import numpy as np
import pandas as pd


QUANTILES = {
    "lower_95": 0.025,
    "lower_80": 0.10,
    "lower_50": 0.25,
    "median": 0.50,
    "upper_50": 0.75,
    "upper_80": 0.90,
    "upper_95": 0.975,
}


def horizon_totals(paths, horizon: int, gap_days: int = 7) -> np.ndarray:
    """Sum each draw's forecast days, preserving correlation within the path.

    Paths have shape (draws, days), with the reporting gap first. A seven-day
    gap and fourteen-day forecast therefore require 21 columns.
    """
    paths = np.asarray(paths, dtype=float)
    if paths.ndim != 2 or paths.shape[0] == 0:
        raise ValueError("paths must be a nonempty (draws, days) array")
    if not isinstance(horizon, (int, np.integer)) or horizon <= 0:
        raise ValueError("horizon must be a positive integer")
    if not isinstance(gap_days, (int, np.integer)) or gap_days < 0:
        raise ValueError("gap_days must be a nonnegative integer")
    if paths.shape[1] < gap_days + horizon:
        raise ValueError("paths do not include the requested forecast horizon")
    if not np.isfinite(paths).all() or (paths < 0).any():
        raise ValueError("posterior paths must contain finite nonnegative counts")
    return paths[:, gap_days : gap_days + horizon].sum(axis=1)


def summarize_totals(totals) -> dict[str, float]:
    """Return mean and central 50%, 80%, and 95% intervals."""
    totals = np.asarray(totals, dtype=float)
    if totals.ndim != 1 or totals.size == 0:
        raise ValueError("totals must be a nonempty one-dimensional array")
    if not np.isfinite(totals).all() or (totals < 0).any():
        raise ValueError("totals must be finite and nonnegative")
    quantiles = np.quantile(totals, list(QUANTILES.values()))
    return {
        "mean": float(totals.mean()),
        **{name: float(value) for name, value in zip(QUANTILES, quantiles)},
    }


def summarize_trajectory(paths, horizon: int, gap_days: int = 7) -> dict[str, float]:
    """Summarize correlated trajectories at the requested horizon."""
    return summarize_totals(horizon_totals(paths, horizon, gap_days))


def score_summary(
    summary: dict[str, float],
    observations,
    population: float,
    horizon: int,
) -> dict[str, float | str]:
    """Score a forecast against complete daily targets.

    A missing date must be represented by NaN or an absent item. A missing
    value leaves the horizon pending. Negative, fractional, or infinite
    values mark it invalid. The caller aligns observations to calendar dates
    and supplies truth-vintage metadata.
    """
    if not np.isfinite(population) or population <= 0:
        raise ValueError("population must be finite and positive")
    if not isinstance(horizon, (int, np.integer)) or horizon <= 0:
        raise ValueError("horizon must be a positive integer")
    values = np.asarray(observations, dtype=float)
    if values.ndim != 1 or len(values) > horizon:
        raise ValueError("observations must contain at most horizon daily values")
    if np.isinf(values).any() or (values[~np.isnan(values)] < 0).any():
        return {"truth_status": "invalid"}
    present = values[~np.isnan(values)]
    if np.any(present != np.floor(present)):
        return {"truth_status": "invalid"}
    if len(values) != horizon or len(present) != horizon:
        return {"truth_status": "pending"}

    predicted = np.array([summary[name] for name in QUANTILES], dtype=float)
    if not np.isfinite(predicted).all() or np.any(np.diff(predicted) < 0):
        raise ValueError("forecast quantiles must be finite and ordered")
    observed = float(values.sum())
    error = float(summary["median"]) - observed
    weighted = 0.5 * abs(error)
    result: dict[str, float | str] = {
        "truth_status": "scored",
        "observed_total": observed,
        "absolute_error": abs(error),
        "signed_error": error,
    }
    for level, alpha in ((50, 0.50), (80, 0.20), (95, 0.05)):
        lower = float(summary[f"lower_{level}"])
        upper = float(summary[f"upper_{level}"])
        width = upper - lower
        interval_score = width + (2.0 / alpha) * (
            max(lower - observed, 0.0) + max(observed - upper, 0.0)
        )
        weighted += (alpha / 2.0) * interval_score
        result[f"coverage_{level}"] = float(lower <= observed <= upper)
        result[f"width_{level}"] = width
    result["wis"] = weighted / 3.5
    result["wis_per_100k"] = result["wis"] * 100_000 / population
    return result


def summarize_scores(scores: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    """Aggregate forecast rows by country and horizon and then macro-average.

    Input contains one row per planned forecast, including abstentions and
    pending labels. Required columns are country_code, horizon, status
    (issued for a forecast), truth_status and the fields from score_summary
    for scored rows. Numeric columns may be empty for abstentions.
    """
    required = {"country_code", "horizon", "status", "truth_status"}
    missing = required - set(scores.columns)
    if missing:
        raise ValueError(f"missing score columns: {sorted(missing)}")
    measures = [
        "wis_per_100k",
        "absolute_error",
        "signed_error",
        "coverage_50",
        "coverage_80",
        "coverage_95",
        "width_50",
        "width_80",
        "width_95",
    ]
    rows = scores.copy()
    for column in measures:
        if column not in rows:
            rows[column] = np.nan
    rows["issued"] = rows["status"].eq("issued")
    rows["scored"] = rows["issued"] & rows["truth_status"].eq("scored")
    rows.loc[~rows["scored"], measures] = np.nan
    grouped = rows.groupby(["country_code", "horizon"], dropna=False)
    result = grouped.agg(
        planned=("status", "size"),
        issued=("issued", "sum"),
        scored=("scored", "sum"),
        wis_per_100k=("wis_per_100k", "mean"),
        mae=("absolute_error", "mean"),
        bias=("signed_error", "mean"),
        coverage_50=("coverage_50", "mean"),
        coverage_80=("coverage_80", "mean"),
        coverage_95=("coverage_95", "mean"),
        width_50=("width_50", "mean"),
        width_80=("width_80", "mean"),
        width_95=("width_95", "mean"),
    ).reset_index()
    result["issued_fraction"] = result["issued"] / result["planned"]
    result["scored_fraction"] = result["scored"] / result["planned"]
    by_horizon = result.groupby("horizon")["wis_per_100k"].mean()
    # A single available horizon cannot stand in for the two-horizon primary.
    primary = (
        float(by_horizon.loc[[7, 14]].mean())
        if {7, 14}.issubset(by_horizon.index)
        and by_horizon.loc[[7, 14]].notna().all()
        else float("nan")
    )
    summary = {
        "wis_per_100k_horizon_7": float(by_horizon.get(7, np.nan)),
        "wis_per_100k_horizon_14": float(by_horizon.get(14, np.nan)),
        "wis_per_100k_primary": primary,
    }
    return result, summary
