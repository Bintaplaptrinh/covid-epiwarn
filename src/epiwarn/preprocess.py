"""Build an origin-specific training panel without future observations."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .backtest import REPORTING_LAG_DAYS


@dataclass
class Fold:
    origin: pd.Timestamp
    cutoff: pd.Timestamp
    training: pd.DataFrame
    fit_regions: list
    issue_regions: list
    ledger: pd.DataFrame
    recent_counts: dict
    populations: dict


def prepare_fold(panel, origin, study_start=None, lag_days=REPORTING_LAG_DAYS):
    """Use source dates through origin minus the reporting embargo, inclusive."""
    origin = pd.Timestamp(origin).normalize()
    cutoff = origin - pd.Timedelta(days=lag_days)
    available = panel.loc[panel["date"] <= cutoff]
    if study_start is not None:
        available = available.loc[available["date"] >= pd.Timestamp(study_start).normalize()]
    history = dict(iter(available.groupby("code", sort=False)))
    no_history = available.iloc[:0]
    roster = panel.attrs.get("countries")
    if roster is None:
        roster = panel.drop_duplicates("code").set_index("code")["country"].to_dict()
    training_parts = []
    ledger_rows = []
    recent_counts = {}
    populations = {}
    fit_regions = []
    issue_regions = []

    for code, country in roster.items():
        raw = history.get(code, no_history)
        # Duplicate source keys are invalid, including all copies. Keep a single
        # representative solely to construct an auditable daily calendar.
        raw = raw.drop_duplicates("date", keep="first").set_index("date")
        start = raw.index.min() if len(raw) else cutoff
        calendar = raw.reindex(pd.date_range(start, cutoff, freq="D"))
        calendar["valid_count"] = calendar["valid_count"].eq(True)
        positive_population = calendar.loc[
            np.isfinite(calendar["population"]) & (calendar["population"] > 0),
            "population",
        ]
        population = float(positive_population.iloc[-1]) if len(positive_population) else np.nan
        populations[code] = population

        usable = calendar["new_cases"].where(calendar["valid_count"])
        trailing = usable.shift(1).rolling(7, min_periods=7).mean()
        # A response on Sunday must not select itself as a cadence observation.
        previous_sunday = calendar.index - pd.to_timedelta(
            (calendar.index.weekday + 1) % 7 + (calendar.index.weekday == 6) * 7,
            unit="D",
        )
        complete_week = usable.resample("W-SUN").count().eq(7)
        complete_cadence = complete_week.rolling(8).sum().eq(8)
        positive_week = usable.gt(0).resample("W-SUN").sum().ge(4)
        daily_cadence = complete_cadence & positive_week.rolling(8).sum().ge(6)
        cadence_mask = daily_cadence.reindex(previous_sunday, fill_value=False).to_numpy()
        eligible = calendar["valid_count"].to_numpy() & trailing.notna().to_numpy() & cadence_mask
        if not np.isfinite(population) or population <= 0:
            eligible[:] = False
        dates = calendar.index[eligible]
        part = pd.DataFrame({
            "code": code,
            "date": dates,
            "y": calendar.loc[dates, "new_cases"].to_numpy(dtype=np.int64),
            "x": np.log1p(trailing.loc[dates].to_numpy(dtype=float) * 100_000 / population),
            "population": population,
        })
        enough_history = len(part) >= 84
        if enough_history:
            fit_regions.append(code)
            training_parts.append(part)
        sunday = pd.offsets.Week(weekday=6).rollback(cutoff)
        cadence_ok = daily_cadence.get(sunday, False)
        cadence_reason = (
            "non_daily_reporting" if complete_cadence.get(sunday, False)
            else "incomplete_cadence_weeks"
        )
        recent = usable.reindex(pd.date_range(end=cutoff, periods=7, freq="D"))
        recent_ok = recent.notna().all()
        if raw.empty:
            status = "no_source_rows"
        elif not np.isfinite(population) or population <= 0:
            status = "invalid_population"
        elif not enough_history:
            status = "insufficient_history"
        elif not cadence_ok:
            status = cadence_reason
        elif not recent_ok:
            status = "incomplete_recent_counts"
        else:
            status = "eligible"
            issue_regions.append(code)
            recent_counts[code] = recent.to_numpy(dtype=np.int64)
        ledger_rows.append({
            "code": code, "country": country, "origin": origin.date().isoformat(),
            "cutoff": cutoff.date().isoformat(), "training_rows": len(part),
            "population": population, "cadence_ok": cadence_ok,
            "recent_counts_ok": bool(recent_ok), "status": status,
        })

    if len(fit_regions) < 2:
        for row in ledger_rows:
            if row["status"] == "eligible":
                row["status"] = "insufficient_regions"
        issue_regions = []
        recent_counts = {}
    columns = ["code", "date", "y", "x", "population"]
    training = pd.concat(training_parts, ignore_index=True) if training_parts else pd.DataFrame(columns=columns)
    return Fold(
        origin, cutoff, training, fit_regions, issue_regions,
        pd.DataFrame(ledger_rows), recent_counts, populations,
    )
