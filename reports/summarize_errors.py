"""Recompute matched errors from notebooks 02–05 without refitting."""
from pathlib import Path
import numpy as np
import pandas as pd

folder = Path(__file__).resolve().parents[1] / "artifacts/pilot_weekly_2021_2022"
groups = ["split", "model", "target", "estimate"]
tables = []
countries = []


def summarize(df, estimate, truth, task):
    keys = ["split", "code", "origin", "target"]
    assert set(df.model) == {"static", "dynamic"}
    assert not df.duplicated(keys + ["model"]).any()
    pairs = df.groupby(keys)
    assert pairs.size().eq(2).all() and pairs[truth].nunique().eq(1).all()
    error = df[estimate] - df[truth]
    assert np.isfinite(error).all()
    if estimate == "mean":
        np.testing.assert_allclose(error**2, df.mse_term)
        np.testing.assert_allclose(error.abs(), df.mae_term)
    if estimate == "probability":
        np.testing.assert_allclose(error**2, df.brier)
    rows = df.assign(estimate=estimate, ae=error.abs(), se=error**2)
    by_country = rows.groupby(groups + ["code"]).agg(
        n=("ae", "size"), mae=("ae", "mean"), mse=("se", "mean")
    ).reset_index()
    countries.append(by_country.assign(task=task, rmse=np.sqrt(by_country.mse)))
    for method, data in [("country_equal", by_country), ("pooled", rows)]:
        if method == "country_equal":
            summary = data.groupby(groups).agg(n=("n", "sum"), countries=("code", "size"),
                                               mae=("mae", "mean"), mse=("mse", "mean"))
        else:
            summary = data.groupby(groups).agg(n=("ae", "size"), countries=("code", "nunique"),
                                               mae=("ae", "mean"), mse=("se", "mean"))
        tables.append(summary.reset_index().assign(task=task, weighting=method,
                                                    rmse=np.sqrt(summary.mse.to_numpy())))


if __name__ == "__main__":
    counts = pd.read_csv(folder / "matched.csv")
    assert counts.healthy.all() and counts.truth_status.eq("scored").all()
    counts["target"] = counts.horizon.astype(str) + "d"
    for point in ["mean", "median"]:
        summarize(counts, point, "observed_total", "cases")
    for task in ["alerts", "growth"]:
        events = pd.read_csv(folder / (task + ".csv")).query("paired_ok").copy()
        events["target"] = events.event if task == "growth" else events.horizon.astype(str) + "d"
        summarize(events, "probability", "observed", task)
    totals = pd.concat(tables, ignore_index=True)
    totals.to_csv(folder / "mae_rmse.csv", index=False)
    pd.concat(countries, ignore_index=True).to_csv(folder / "mae_rmse_country.csv", index=False)
    print(totals.query("weighting=='country_equal' and (split=='test' or estimate=='mean')").drop(columns=["weighting","mse"]).round(5).to_string(index=False))
    print(counts.query("model=='static' and horizon==7").groupby(["split","code"]).size())
