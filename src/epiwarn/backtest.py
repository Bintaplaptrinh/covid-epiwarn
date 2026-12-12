"""Study origin calendar and complete-horizon observed labels."""

import pandas as pd


REPORTING_LAG_DAYS = 7


def initial_eda_cutoff(start):
    """Allow 8 complete cadence weeks and 12 weeks of training responses."""
    first_monday = pd.offsets.Week(weekday=0).rollforward(pd.Timestamp(start))
    return first_monday + pd.Timedelta(weeks=20, days=-1)


def study_origins(start, end):
    """Plan weekly origins whose 14-day target fits inside the snapshot."""
    first = initial_eda_cutoff(start) + pd.Timedelta(days=REPORTING_LAG_DAYS)
    last = end - pd.Timedelta(days=14)
    origins = pd.date_range(first, last, freq="W-SUN")
    # Allow short snapshots to retain a development split. Leave two Sundays
    # between splits so the last development label matures by the test cutoff.
    n_dev = min(26, max(1, (len(origins) - 2) // 2))
    return {"development": origins[:n_dev], "test": origins[n_dev + 2:]}


def get_truth(panel, code, origin, horizon):
    """Obtain a complete calendar-window label and explicit validity status."""
    if horizon not in (7, 14):
        raise ValueError("horizon must be 7 or 14")
    origin = pd.Timestamp(origin).normalize()
    dates = pd.date_range(origin + pd.Timedelta(days=1), periods=horizon, freq="D")
    group = panel.loc[(panel["code"] == code) & panel["date"].isin(dates)].copy()
    if group["date"].duplicated().any():
        return {"status": "invalid_duplicate", "observed": None}
    group = group.set_index("date").reindex(dates)
    if group["code"].isna().any():
        return {"status": "missing_dates", "observed": None}
    if not group["valid_count"].fillna(False).all():
        return {"status": "invalid_or_missing_count", "observed": None}
    return {"status": "scored", "observed": int(group["new_cases"].sum())}
