"""Matched 2021–22 notebook experiment. Independent of the production calendar."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from .snapshot import COUNTRIES, read_panel
from .preprocess import prepare_fold
from .evaluate import summarize_totals, score_summary

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "artifacts/baseline-verified"
OUT = ROOT / "artifacts/pilot_weekly_2021_2022"
SHA = "4be546959b228051ef8584eeecd3f913f22fa23a8e61d922ea920e906c876906"
START, END = "2021-01-01", "2022-12-31"
CALENDAR = {t: split for split, first, last in [
    ("development", "2022-07-03", "2022-09-11"),
    ("test", "2022-10-02", "2022-12-11")]
    for t in pd.date_range(first, last, freq="W-SUN")}


def panel_data():
    panel = read_panel(ROOT/"dataset/07dec20267/compact.csv", SHA, COUNTRIES)
    return panel.loc[panel.date.between(START, END)].copy()


def folds(panel):
    for t in CALENDAR:
        yield prepare_fold(panel, t, study_start=START, lag_days=7)


def seed(f):
    return 42 + (f.origin - pd.Timestamp(START)).days


def weekly_training(f):
    """Monday-Sunday totals of the same eligible response days as Static."""
    dates = pd.date_range(f.training.date.min(), f.cutoff)
    y = f.training.pivot(index="code", columns="date", values="y").reindex(
        index=f.issue_regions, columns=dates).to_numpy(float)
    if dates[0].weekday()!=0 or dates[-1].weekday()!=6 or not np.isfinite(y).all():
        raise ValueError("Expected contiguous eligible weeks through cutoff")
    return y.reshape(len(y), -1, 7).sum(2)


def dynamic(f):
    import pymc as pm
    import arviz as az
    y = weekly_training(f)
    exposure = np.array([f.populations[c]/100000 for c in f.issue_regions])
    with pm.Model():
        alpha = pm.Normal("alpha", 0, 1.5)
        tau = pm.HalfNormal("tau", 1)
        sigma = pm.HalfNormal("sigma", .2*np.sqrt(7), shape=len(y))
        b = pm.Flat("b", shape=y.shape, initval=np.log((y+.5)/exposure[:,None]))
        pm.Potential("initial", pm.logp(pm.Normal.dist(alpha,tau),b[:,0]).sum())
        pm.Potential("step", pm.logp(pm.Normal.dist(0,sigma[:,None]),
                                     b[:,1:]-b[:,:-1]).sum())
        pm.Poisson("cases", mu=exposure[:,None]*pm.math.exp(b), observed=y.astype(int))
        fit = pm.sample(draws=2000, tune=1500, chains=4, cores=1, init="adapt_diag",
                        target_accept=.95, random_seed=seed(f), progressbar=False,
                        compute_convergence_checks=False)
    summary = az.summary(fit, var_names=["alpha","tau","sigma","b"], kind="diagnostics", round_to="none")
    diag = dict(max_rhat=float(summary.r_hat.max()), min_ess_bulk=float(summary.ess_bulk.min()),
                min_ess_tail=float(summary.ess_tail.min()), divergences=int(fit.sample_stats.diverging.sum().item()),
                finite=bool(np.isfinite(summary[["r_hat","ess_bulk","ess_tail"]]).all().all()))
    state = np.asarray(fit.posterior["b"])[...,-1].reshape(-1,len(y))
    vol = np.asarray(fit.posterior["sigma"]).reshape(-1,len(y))
    rng = np.random.default_rng(seed(f)+100000)
    shocks = rng.normal(size=(*state.shape,3))*vol[:,:,None]
    rate = exposure[None,:,None]*np.exp(state[:,:,None]+shocks.cumsum(2))
    if not np.isfinite(rate).all() or rate.max()>1e9:
        raise ValueError(f"Unstable weekly forecast at {f.origin}")
    return rng.poisson(rate), diag


def path_file(model, f):
    return OUT/model/f"{f.origin.date()}.npz"


def save_dynamic(f):
    dest = path_file("dynamic", f)
    dest.parent.mkdir(exist_ok=True, parents=True)
    if not dest.exists():
        paths, diag = dynamic(f)
        tmp = dest.with_suffix(".tmp.npz")
        np.savez_compressed(tmp, paths=paths, issue_regions=f.issue_regions,
                            diag=json.dumps(diag), sha=SHA, seed=seed(f))
        tmp.replace(dest)
    return str(f.origin.date())


def save_static(f, refit=False):
    dest = path_file("static", f)
    dest.parent.mkdir(exist_ok=True, parents=True)
    if dest.exists() and not refit:
        return
    if not refit and (ARCHIVE/"run.json").exists():
        meta = json.loads((ARCHIVE/"run.json").read_text(encoding="utf8"))
        date = str(f.origin.date())
        diag = meta["diagnostics_by_origin"][date]
        if (meta["data_sha256"], meta["draws"], meta["tune"], meta["chains"], diag["seed"]) != (SHA,2000,1500,4,seed(f)):
            raise ValueError("Incompatible static sampler or snapshot")
        ledger = pd.read_csv(ARCHIVE/"eligibility.csv")
        keys = ["code","cutoff","training_rows","population","status"]
        pd.testing.assert_frame_equal(ledger.loc[ledger.origin==date,keys].reset_index(drop=True),
                                      f.ledger[keys].reset_index(drop=True),check_dtype=False)
        with np.load(ARCHIVE/"posterior"/dest.name) as z:
            if list(z["issue_regions"])!=f.issue_regions or list(z["fit_regions"])!=f.fit_regions:
                raise ValueError("Region order mismatch")
            paths = z["paths"]
    else:
        from .baseline import fit_model, simulate_paths
        fit = fit_model(f, draws=2000,tune=1500,chains=4,seed=seed(f))
        paths, diag = simulate_paths(fit,f,seed=seed(f)+100000), fit.diagnostics
    np.savez_compressed(dest, paths=paths, issue_regions=f.issue_regions,
                        diag=json.dumps(diag), sha=SHA, seed=seed(f))


def load_paths(model, f):
    with np.load(path_file(model,f)) as z:
        paths, diag = z["paths"], json.loads(str(z["diag"]))
        if (str(z["sha"])!=SHA or int(z["seed"])!=seed(f) or
                list(z["issue_regions"])!=f.issue_regions or paths.shape!=(8000,len(f.issue_regions),3 if model=="dynamic" else 21)):
            raise ValueError("Mismatched forecast bundle")
    healthy = (diag["finite"] and diag["divergences"]==0 and diag["max_rhat"]<1.01
               and min(diag["min_ess_bulk"],diag["min_ess_tail"])>=400)
    diag["peak_draw"] = int(paths.max())
    diag["mcmc_ok"] = healthy
    stable = (paths.min(axis=(0,2))>=0) & (paths.max(axis=(0,2))<=1e9)
    diag["held_codes"] = ",".join(np.array(f.issue_regions)[~stable])
    return paths[:,:,(1 if model=="dynamic" else 7):], diag, stable & healthy


def evaluate(model, panel):
    from .decision import intervention_decisions
    rows, diagnostics, decisions, ledgers = [], [], [], []
    for f in folds(panel):
        if model=="static":
            save_static(f)
        elif model=="dynamic":
            save_dynamic(f)
        else:
            raise ValueError(model)
        paths, diag, usable = load_paths(model,f)
        ledgers.append(f.ledger.assign(split=CALENDAR[f.origin]))
        diagnostics.append(dict(origin=f.origin, healthy=usable.all(), **{k:diag[k] for k in
                            ("max_rhat","min_ess_bulk","min_ess_tail","divergences","peak_draw","mcmc_ok","held_codes")}))
        for i,c in enumerate(f.issue_regions):
            ok = bool(usable[i])
            truth = panel.loc[panel.code.eq(c)].set_index("date")
            for h in (7,14):
                days = pd.date_range(f.origin+pd.Timedelta(days=1),periods=h)
                obs = truth.new_cases.where(truth.valid_count).reindex(days).to_numpy(float)
                if not ok:
                    from .backtest import get_truth
                    label = get_truth(panel,c,f.origin,h)
                    rows.append(dict(model=model,origin=f.origin,split=CALENDAR[f.origin],code=c,
                                     horizon=h,healthy=False,cutoff=f.cutoff,population=f.populations[c],
                                     truth_status=label["status"],observed_total=label["observed"]))
                    continue
                totals = target_total(paths[:,i],h)
                s = summarize_totals(totals)
                metrics = score_summary(s,obs,f.populations[c],h)
                rows.append(dict(model=model,origin=f.origin,split=CALENDAR[f.origin],code=c,
                                 horizon=h,healthy=ok,cutoff=f.cutoff,population=f.populations[c],
                                 **s,**metrics))
                decisions.append(intervention_decisions(totals,f.populations[c],h).assign(
                    code=c,origin=f.origin,split=CALENDAR[f.origin],healthy=ok))
    scores = pd.DataFrame(rows)
    scores["mean_error"] = scores["mean"]-scores.observed_total
    scores["mae_term"] = scores.mean_error.abs()
    scores["mse_term"] = scores.mean_error**2
    diag = pd.DataFrame(diagnostics)
    for name,table in [("scores",scores),("diagnostics",diag),("eligibility",pd.concat(ledgers)),
                       ("decisions",pd.concat(decisions))]:
        table.to_csv(OUT/model/(name+".csv"),index=False)
    return scores, diag


def decision_threshold(p, fp=1., fn=4.):
    """Binary decision with zero costs for both correct outcomes."""
    if not (0 <= p <= 1 and np.isfinite([fp,fn]).all() and fp>0 and fn>0):
        raise ValueError("Invalid probability or cost")
    eta = fp/(fp+fn)
    return eta, bool(p>=eta)


def target_total(paths, horizon):
    if horizon not in (7,14) or paths.shape[-1] not in (2,14):
        raise ValueError("Expected two weekly totals or fourteen daily counts")
    return paths[...,:horizon//7 if paths.shape[-1]==2 else horizon].sum(-1)


def weekly_events(paths):
    """Strict growth, and strict growth above 20%, within each draw."""
    w1 = target_total(paths,7)
    w2 = target_total(paths,14)-w1
    return {"growth": w2>w1, "surge_20": 5*w2>6*w1}


def events(panel, kind):
    if kind not in ("alerts","growth"):
        raise ValueError(kind)
    rows = []
    for f in folds(panel):
        sources = {m:load_paths(m,f) for m in ("static","dynamic")}
        for i,c in enumerate(f.issue_regions):
            paired_ok = all(v[2][i] for v in sources.values())
            series = panel.loc[panel.code==c].set_index("date")
            y = series.new_cases.where(series.valid_count).asfreq("D")
            history = y.loc[START:f.cutoff]
            truth = y.reindex(pd.date_range(f.origin+pd.Timedelta(days=1),periods=14)).to_numpy(float)
            for m,(paths,_,usable) in sources.items():
                ok = bool(usable[i])
                base = dict(model=m, code=c, origin=f.origin, split=CALENDAR[f.origin],
                            cutoff=f.cutoff, healthy=ok, paired_ok=paired_ok)
                if not ok:
                    for key in ((7,14) if kind=="alerts" else ("growth","surge_20")):
                        rows.append(dict(**base, **{("horizon" if kind=="alerts" else "event"):key},
                                         probability=np.nan,observed=np.nan))
                    continue
                if kind=="alerts":
                    for h in (7,14):
                        limit = history.rolling(h).sum().quantile(.9)
                        if not np.isfinite(limit):
                            raise ValueError("Insufficient threshold history")
                        p = float((target_total(paths[:,i],h)>limit).mean())
                        eta,alert = decision_threshold(p)
                        observed = float(truth[:h].sum()>limit) if np.isfinite(truth[:h]).all() else np.nan
                        rows.append(dict(**base,horizon=h,limit=limit,probability=p,
                                         eta=eta,alert=alert,observed=observed))
                else:
                    actual = weekly_events(truth)
                    for name,draws in weekly_events(paths[:,i]).items():
                        observed = float(actual[name]) if np.isfinite(truth).all() else np.nan
                        rows.append(dict(**base,event=name,probability=draws.mean(),observed=observed))
    result = pd.DataFrame(rows)
    result["brier"] = (result.probability-result.observed)**2
    if kind=="alerts":
        result["loss"] = np.where(result.alert.eq(True),1-result.observed,4*result.observed)
    result.to_csv(OUT/(kind+".csv"),index=False)
    return result


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=5) as pool:
        for date in pool.map(save_dynamic, folds(panel_data())):
            print(date, flush=True)
