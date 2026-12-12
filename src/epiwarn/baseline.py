"""Hierarchical Poisson baseline with full posterior predictive paths."""

from dataclasses import dataclass

import arviz as az
import numpy as np
import pymc as pm


@dataclass
class FitResult:
    idata: object
    diagnostics: dict
    fit_regions: list


def fit_model(fold, draws=500, tune=500, chains=4, seed=42, target_accept=0.95):
    """Sample the specified Poisson hierarchy and report convergence measures.

    Returns all chains, even when diagnostics are unhealthy. The caller controls
    whether evidence meets the release gate.
    """
    if len(fold.fit_regions) < 2:
        raise ValueError("At least two regions with sufficient history are required")
    if not fold.issue_regions:
        raise ValueError("No region is eligible for a forecast at this origin")
    train = fold.training
    region_index = train["code"].map({code: i for i, code in enumerate(fold.fit_regions)})
    if region_index.isna().any():
        raise ValueError("Training data contains an unknown region")
    x = train["x"].to_numpy(dtype=float)
    population = train["population"].to_numpy(dtype=float)
    y = train["y"].to_numpy(dtype=np.int64)
    region_index = region_index.to_numpy(dtype=int)

    # Centering x and sampling each country intercept directly preserves the
    # priors while avoiding a narrow alpha/region-effect ridge.
    x_center = float(x.mean())
    with pm.Model(coords={"region": fold.fit_regions}):
        beta = pm.TruncatedNormal("beta", mu=0.8, sigma=0.35, lower=0, upper=1)
        alpha = pm.Normal("alpha", mu=0, sigma=1.5)
        tau = pm.HalfNormal("tau", sigma=1)
        country_center = pm.Normal(
            "country_center", mu=alpha + beta * x_center, sigma=tau, dims="region"
        )
        u = pm.Deterministic("u", country_center - alpha - beta * x_center, dims="region")
        mu = pm.math.exp(
            np.log(population / 100_000) + country_center[region_index]
            + beta * (x - x_center)
        )
        pm.Poisson("observed", mu=mu, observed=y)
        idata = pm.sample(
            draws=draws, tune=tune, chains=chains, cores=1,
            random_seed=seed, target_accept=target_accept,
            progressbar=False, compute_convergence_checks=False,
            return_inferencedata=True,
        )
    summary = az.summary(idata, var_names=["alpha", "tau", "beta", "u"], kind="diagnostics")
    divergences = int(idata.sample_stats["diverging"].sum().item())
    rhat = float(summary["r_hat"].max())
    bulk = float(summary["ess_bulk"].min())
    tail = float(summary["ess_tail"].min())
    finite = bool(np.isfinite(summary[["r_hat", "ess_bulk", "ess_tail"]].to_numpy()).all())
    diagnostics = {
        "divergences": divergences,
        "max_rhat": rhat,
        "min_ess_bulk": bulk,
        "min_ess_tail": tail,
        "finite": finite,
        "healthy": bool(finite and divergences == 0 and rhat < 1.01 and bulk >= 400 and tail >= 400),
        "draws_per_chain": int(draws),
        "tune": int(tune),
        "chains": int(chains),
        "seed": int(seed),
        "target_accept": float(target_accept),
        "parameter_diagnostics": summary.to_dict(orient="index"),
    }
    return FitResult(idata=idata, diagnostics=diagnostics, fit_regions=list(fold.fit_regions))


def simulate_paths(fit, fold, seed=43, bridge_days=7, forecast_days=14):
    """Draw daily counts for each issue region from cutoff+1 through origin+14.

    The result shape is (posterior draw, issue region, day), where the first
    seven days bridge the reporting delay. Each path retains one common draw
    of all coefficients and updates its own trailing seven-day mean.
    """
    if (fold.origin - fold.cutoff).days != bridge_days:
        raise ValueError("Bridge length must match the fold embargo")
    posterior = fit.idata.posterior
    alpha = np.asarray(posterior["alpha"]).reshape(-1)
    beta = np.asarray(posterior["beta"]).reshape(-1)
    u = np.asarray(posterior["u"]).reshape(len(alpha), len(fit.fit_regions))
    draws = len(alpha)
    paths = np.empty((draws, len(fold.issue_regions), bridge_days + forecast_days), dtype=np.int64)
    rng = np.random.default_rng(seed)

    for i, code in enumerate(fold.issue_regions):
        region = fit.fit_regions.index(code)
        history = np.tile(fold.recent_counts[code], (draws, 1))
        exposure = fold.populations[code] / 100_000
        intercept = np.log(exposure) + alpha + u[:, region]
        for day in range(bridge_days + forecast_days):
            x = np.log1p(history.mean(axis=1) / exposure)
            rate = np.exp(intercept + beta * x)
            if not np.isfinite(rate).all() or (rate > 1e9).any():
                raise ValueError(f"Non-finite or implausibly large predictive rate for {code}")
            count = rng.poisson(rate)
            paths[:, i, day] = count
            history[:, :-1] = history[:, 1:]
            history[:, -1] = count
    return paths
