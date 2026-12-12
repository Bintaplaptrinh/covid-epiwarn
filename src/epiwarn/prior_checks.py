"""Prior predictive checks for the initial training prefix."""

import numpy as np
import pandas as pd
from scipy.stats import truncnorm


def prior_predictive_checks(fold, draws=1000, seed=9001):
    """Summarize 21-day paths under zero and training-era high case histories.

    Population and training rates come only from the fold's available prefix.
    A high history uses the country's 95th percentile trailing rate, rounded to
    a constant seven-day count. The two scenarios use the same parameter draws.
    """
    if draws < 1:
        raise ValueError("draws must be positive")
    rng = np.random.default_rng(seed)
    alpha = rng.normal(0, 1.5, size=draws)
    tau = np.abs(rng.normal(0, 1, size=draws))
    beta = truncnorm.rvs(
        (0 - 0.8) / 0.35, (1 - 0.8) / 0.35,
        loc=0.8, scale=0.35, size=draws, random_state=rng,
    )
    rows = []
    for code in fold.fit_regions:
        exposure = fold.populations[code] / 100_000
        country_x = fold.training.loc[fold.training["code"] == code, "x"]
        typical_rate = float(np.expm1(country_x.quantile(0.5)))
        high_rate = float(np.expm1(country_x.quantile(0.95)))
        country_effect = tau * rng.normal(size=draws)
        for scenario, starting_rate in (("zero_history", 0.0), ("high_history", high_rate)):
            initial_count = int(round(starting_rate * exposure))
            history = np.full((draws, 7), initial_count, dtype=np.float64)
            generated = np.full((draws, 21), np.nan, dtype=np.float64)
            active = np.ones(draws, dtype=bool)
            for day in range(21):
                predictor = np.log1p(history.mean(axis=1) / exposure)
                with np.errstate(over="ignore", invalid="ignore"):
                    mean = np.exp(np.log(exposure) + alpha + country_effect + beta * predictor)
                # numpy's Poisson sampler has an int64 ceiling. Record paths
                # beyond it as unsupported instead of clipping the distribution.
                active &= np.isfinite(mean) & (mean < 1e18)
                count = np.full(draws, np.nan)
                count[active] = rng.poisson(mean[active])
                generated[:, day] = count
                history[:, :-1] = history[:, 1:]
                history[:, -1] = count
            totals = generated[active].sum(axis=1)
            peaks = generated[active].max(axis=1)
            if not len(totals):
                raise ValueError("All prior paths exceeded the simulation range")
            rows.append({
                "code": code,
                "scenario": scenario,
                "population": fold.populations[code],
                "training_median_rate_per_100k": typical_rate,
                "training_high_rate_per_100k": high_rate,
                "initial_daily_count": initial_count,
                "draws": draws,
                "complete_draws": int(active.sum()),
                "overflow_fraction": float(1 - active.mean()),
                "total_21d_above_1e9_fraction": float(
                    ((totals > 1e9).sum() + (~active).sum()) / draws
                ),
                "total_21d_median": float(np.quantile(totals, 0.50)),
                "total_21d_p95": float(np.quantile(totals, 0.95)),
                "total_21d_p99": float(np.quantile(totals, 0.99)),
                "total_21d_max": float(totals.max()),
                "daily_peak_p95": float(np.quantile(peaks, 0.95)),
                "seed": seed,
            })
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=[
        "code", "scenario", "overflow_fraction", "total_21d_above_1e9_fraction",
    ])
