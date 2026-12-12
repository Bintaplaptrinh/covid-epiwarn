"""Execute the raw EDA, retrospective Bayesian baseline, and reporting stages."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import numpy as np
import pandas as pd

from .backtest import REPORTING_LAG_DAYS, get_truth, initial_eda_cutoff, study_origins
from .decision import intervention_decisions
from .evaluate import horizon_totals, score_summary, summarize_scores, summarize_totals
from .preprocess import prepare_fold
from .snapshot import read_panel, snapshot_digest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = PROJECT_ROOT / "dataset/07dec20267/compact.csv"
DEFAULT_SHA256 = "4be546959b228051ef8584eeecd3f913f22fa23a8e61d922ea920e906c876906"


def write_json(path, value):
    def clean(item):
        if isinstance(item, dict):
            return {key: clean(val) for key, val in item.items()}
        if isinstance(item, (list, tuple)):
            return [clean(val) for val in item]
        if isinstance(item, (float, np.floating)) and not np.isfinite(item):
            return None
        if isinstance(item, np.generic):
            return item.item()
        return item

    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(clean(value), indent=2, default=str, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def execute_eda(data_path, expected_hash, output):
    """Execute the raw inspection before building any modelling panel."""
    import nbformat
    from nbclient import NotebookClient
    from nbconvert import HTMLExporter

    notebook_path = PROJECT_ROOT / "notebooks/01_raw_eda.ipynb"
    notebook = nbformat.read(notebook_path, as_version=4)
    previous = {key: os.environ.get(key) for key in ("EPIWARN_DATASET_PATH", "EPIWARN_EXPECTED_SHA256")}
    os.environ["EPIWARN_DATASET_PATH"] = str(data_path)
    os.environ["EPIWARN_EXPECTED_SHA256"] = expected_hash
    try:
        NotebookClient(
            notebook, timeout=600, kernel_name="python3",
            resources={"metadata": {"path": str(PROJECT_ROOT)}},
        ).execute()
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    nbformat.write(notebook, output / "eda.ipynb")
    html, _ = HTMLExporter().from_notebook_node(notebook)
    (output / "eda.html").write_text(html, encoding="utf-8")


def git_revision():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def source_fingerprint():
    digest = sha256()
    paths = sorted((PROJECT_ROOT / "src/epiwarn").glob("*.py"))
    paths.extend([PROJECT_ROOT / "pyproject.toml", PROJECT_ROOT / "notebooks/01_raw_eda.ipynb"])
    paths.extend(sorted((PROJECT_ROOT / "configs").glob("*.yaml")))
    for path in paths:
        digest.update(str(path.relative_to(PROJECT_ROOT)).encode("utf-8"))
        digest.update(path.read_bytes())
    for package in ("numpy", "pandas", "scipy", "pymc", "arviz", "pytensor", "nbclient", "nbformat"):
        try:
            installed = version(package)
        except PackageNotFoundError:
            installed = "missing"
        digest.update(f"{package}=={installed}".encode("utf-8"))
    return digest.hexdigest()


def archive_sources(output):
    """Preserve the working sources and installed package versions for this run."""
    destination = output / "source"
    if destination.exists():
        return
    paths = sorted((PROJECT_ROOT / "src/epiwarn").glob("*.py"))
    paths += [PROJECT_ROOT / "pyproject.toml", PROJECT_ROOT / "notebooks/01_raw_eda.ipynb"]
    paths += sorted((PROJECT_ROOT / "configs").glob("*.yaml"))
    for path in paths:
        target = destination / path.relative_to(PROJECT_ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    packages = subprocess.check_output(
        [sys.executable, "-m", "pip", "freeze", "--all"], text=True,
        stderr=subprocess.DEVNULL,
    )
    (destination / "installed-packages.txt").write_text(packages, encoding="utf-8")


def start_comet(args):
    if not args.comet:
        return None
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    if not os.environ.get("COMET_API_KEY"):
        raise RuntimeError("COMET_API_KEY is required when --comet is selected")
    import comet_ml
    experiment = comet_ml.Experiment(
        project_name=os.environ.get("COMET_PROJECT_NAME", "covid-epiwarn"),
        workspace=os.environ.get("COMET_WORKSPACE") or None,
        log_code=False, log_graph=False, auto_param_logging=False,
        auto_metric_logging=False, parse_args=False, auto_output_logging=None,
        log_env_details=False, log_env_gpu=False, log_env_host=False,
        log_env_cpu=False, log_env_network=False, log_env_disk=False,
        log_git_metadata=False, log_git_patch=False, auto_log_co2=False,
        display_summary_level=0,
    )
    experiment.set_name("hierarchical-poisson-baseline")
    experiment.add_tags(["baseline", "retrospective", "reported-cases"])
    return experiment


def observations_for_score(panel, code, origin, horizon):
    truth = get_truth(panel, code, origin, horizon)
    if truth["status"] != "scored":
        return None, truth["status"]
    start = origin + pd.Timedelta(days=1)
    end = origin + pd.Timedelta(days=horizon)
    values = panel.loc[
        (panel["code"] == code) & panel["date"].between(start, end), "new_cases"
    ].to_numpy(dtype=float)
    return values, "scored"


def posterior_checks(fit, fold, seed):
    """Compare training counts with conditional posterior predictive counts."""
    posterior = fit.idata.posterior
    alpha = np.asarray(posterior["alpha"]).reshape(-1)
    beta = np.asarray(posterior["beta"]).reshape(-1)
    effects = np.asarray(posterior["u"]).reshape(len(alpha), len(fit.fit_regions))
    rng = np.random.default_rng(seed)
    selected = rng.choice(len(alpha), size=min(100, len(alpha)), replace=False)
    rows = []
    for region, code in enumerate(fit.fit_regions):
        data = fold.training.loc[fold.training["code"].eq(code)]
        y = data["y"].to_numpy(dtype=float)
        x = data["x"].to_numpy(dtype=float)
        rate = np.exp(
            np.log(fold.populations[code] / 100_000)
            + alpha[selected, None] + effects[selected, region, None]
            + beta[selected, None] * x[None, :]
        )
        simulated = rng.poisson(rate)
        observed_mean = y.mean()
        means = simulated.mean(axis=1)
        observed = {
            "zero_fraction": np.mean(y == 0),
            "variance_to_mean": np.var(y) / observed_mean if observed_mean else 0.0,
            "upper_95": np.quantile(y, 0.95),
        }
        replicated = {
            "zero_fraction": np.mean(simulated == 0, axis=1),
            "variance_to_mean": np.divide(
                simulated.var(axis=1), means, out=np.zeros_like(means), where=means > 0
            ),
            "upper_95": np.quantile(simulated, 0.95, axis=1),
        }
        for name, value in observed.items():
            rows.append({
                "origin": fold.origin.date().isoformat(), "country_code": code,
                "statistic": name, "observed": float(value),
                "replicated_median": float(np.median(replicated[name])),
                "replicated_lower_95": float(np.quantile(replicated[name], 0.025)),
                "replicated_upper_95": float(np.quantile(replicated[name], 0.975)),
                "training_rows": len(y),
            })
    return rows


def run_fold(panel, origin, args, output, split="custom"):
    fold = prepare_fold(panel, origin)
    origin_text = origin.date().isoformat()
    fold.ledger["split"] = split
    fold.ledger["run_id"] = output.name
    ledger = fold.ledger.to_dict(orient="records")
    forecasts, scores, decisions = [], [], []
    diagnostics = {"healthy": False, "reason": "no_eligible_regions"}
    checks = []
    paths = None
    if fold.issue_regions:
        from .baseline import fit_model, simulate_paths

        offset = origin.toordinal()
        fit = fit_model(fold, draws=args.draws, tune=args.tune, chains=4, seed=args.seed + offset)
        diagnostics = fit.diagnostics
        checks = posterior_checks(fit, fold, args.seed + offset + 200_000)
        paths = simulate_paths(fit, fold, seed=args.seed + offset + 100_000)
        posterior = {
            name: np.asarray(fit.idata.posterior[name])
            for name in ("alpha", "beta", "tau", "u")
        }
        np.savez_compressed(
            output / "posterior" / f"{origin_text}.npz",
            paths=paths, issue_regions=np.asarray(fold.issue_regions),
            fit_regions=np.asarray(fold.fit_regions), **posterior,
        )
    target_panel = panel.loc[panel["date"].between(origin + pd.Timedelta(days=1),
                                                  origin + pd.Timedelta(days=14))]
    for entry in ledger:
        code = entry["code"]
        for horizon in (7, 14):
            row = {
                "run_id": output.name, "model": "hierarchical_poisson",
                "split": split, "country_code": code, "country": entry["country"],
                "origin": origin_text, "cutoff": entry["cutoff"], "horizon": horizon,
                "target_start": (origin + pd.Timedelta(days=1)).date().isoformat(),
                "target_end": (origin + pd.Timedelta(days=horizon)).date().isoformat(),
                "population": entry["population"], "unit": "reported cases",
                "status": "issued" if code in fold.issue_regions else entry["status"],
            }
            score = dict(row)
            if row["status"] == "issued":
                index = fold.issue_regions.index(code)
                totals = horizon_totals(paths[:, index, :], horizon)
                summary = summarize_totals(totals)
                row.update(summary)
                values, label_status = observations_for_score(target_panel, code, origin, horizon)
                if values is None:
                    score["truth_status"] = label_status
                else:
                    score.update(score_summary(summary, values, entry["population"], horizon))
                action_rows = intervention_decisions(totals, entry["population"], horizon)
                for action in action_rows.to_dict(orient="records"):
                    decisions.append({**row, **action})
            else:
                score["truth_status"] = "not_issued"
            score["truth_vintage"] = "retrospective_single_snapshot"
            forecasts.append(row)
            scores.append(score)
    return {"ledger": ledger, "forecasts": forecasts, "scores": scores,
            "decisions": decisions, "posterior_checks": checks, "diagnostics": diagnostics}


def run(args):
    data_path = Path(args.data).resolve()
    output = Path(args.output).resolve()
    expected = args.expected_sha256.lower()
    actual = snapshot_digest(data_path)
    if actual != expected:
        raise ValueError("Data SHA-256 does not match the expected snapshot")
    requested_origin = pd.Timestamp(args.origin).normalize() if args.origin else None
    identity = {
        "data_sha256": actual, "source_sha256": source_fingerprint(),
        "draws": args.draws, "tune": args.tune, "chains": 4, "seed": args.seed,
        "requested_origin": requested_origin.date().isoformat() if args.origin else None,
    }
    output.mkdir(parents=True, exist_ok=True)
    identity_path = output / "identity.json"
    if identity_path.exists():
        if json.loads(identity_path.read_text(encoding="utf-8")) != identity:
            raise ValueError("Output directory contains a different run; choose a new directory")
        if not args.resume:
            raise ValueError("Run already exists; use --resume or choose a new output directory")
    else:
        write_json(identity_path, identity)
    archive_sources(output)
    if source_fingerprint() != identity["source_sha256"]:
        raise RuntimeError("Source changed during run initialization")
    (output / "posterior").mkdir(exist_ok=True)
    (output / "folds").mkdir(exist_ok=True)
    if not (output / "eda.html").exists():
        print("Executing raw EDA", flush=True)
        execute_eda(data_path, actual, output)
    panel = read_panel(data_path, expected_sha256=actual)
    if panel.empty:
        raise ValueError("Snapshot has no country or territory series")
    start, end = panel["date"].min(), panel["date"].max()
    calendar = study_origins(start, end) if not args.origin else {"custom": [requested_origin]}
    schedule = [(origin, split) for split, dates in calendar.items() for origin in dates]
    if not schedule:
        raise ValueError("Snapshot is too short for backtesting after the initial training period")
    design_cutoff = initial_eda_cutoff(start)
    prior_path = output / "prior_checks.csv"
    if not prior_path.exists():
        from .prior_checks import prior_predictive_checks
        prior_origin = design_cutoff + pd.Timedelta(days=REPORTING_LAG_DAYS)
        if args.origin:
            prior_origin = min(prior_origin, requested_origin)
        prior_fold = prepare_fold(panel, prior_origin)
        prior_predictive_checks(prior_fold, seed=args.seed + 9000).to_csv(prior_path, index=False)
    experiment = start_comet(args)
    started = time.monotonic()
    results = []
    try:
        if experiment:
            experiment.log_parameters(identity)
        for index, (origin, split) in enumerate(schedule):
            checkpoint = output / "folds" / f"{origin.date().isoformat()}.json"
            if checkpoint.exists():
                result = json.loads(checkpoint.read_text(encoding="utf-8"))
                print(f"Reusing {origin.date()}", flush=True)
            else:
                print(f"Evaluating {origin.date()} ({index + 1}/{len(schedule)})", flush=True)
                result = run_fold(panel, origin, args, output, split=split)
                write_json(checkpoint, result)
            results.append(result)
            if experiment:
                diagnostics = result["diagnostics"]
                for key in ("max_rhat", "min_ess_bulk", "min_ess_tail", "divergences"):
                    value = diagnostics.get(key)
                    if value is not None and np.isfinite(value):
                        experiment.log_metric(key, value, step=index)
        empty_columns = {
            "decisions": ["country_code", "origin", "horizon", "cost_multiplier", "action",
                          "expected_utility", "selected"],
            "posterior_checks": ["origin", "country_code", "statistic", "observed"],
        }
        for key, name in (("ledger", "eligibility.csv"), ("forecasts", "forecasts.csv"),
                          ("scores", "scores.csv"), ("decisions", "decisions.csv"),
                          ("posterior_checks", "posterior_checks.csv")):
            rows = [row for result in results for row in result[key]]
            pd.DataFrame(rows, columns=None if rows else empty_columns[key]).to_csv(output / name, index=False)
        score_frame = pd.read_csv(output / "scores.csv")
        grouped, primary = summarize_scores(score_frame)
        grouped.to_csv(output / "summary.csv", index=False)
        test_frame = score_frame.loc[score_frame["split"].eq("test")]
        test_grouped, test_primary = summarize_scores(test_frame)
        floor = test_grouped.groupby("country_code")["scored"].min().ge(5).sum() >= 3
        healthy = all(
            item.get("healthy", False) or item.get("reason") == "no_eligible_regions"
            for item in (result["diagnostics"] for result in results)
        )
        passed = bool(not args.origin and healthy and floor)
        safe_primary = {key: (value if np.isfinite(value) else None) for key, value in primary.items()}
        safe_test = {key: (value if np.isfinite(value) else None) for key, value in test_primary.items()}
        metadata = {
            **identity, "run_id": output.name, "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "dataset_path": str(data_path), "model": "hierarchical_poisson",
            "git_revision": git_revision(), "evaluation": "retrospective_single_vintage",
            "study_start": start.date().isoformat(), "snapshot_end": end.date().isoformat(),
            "initial_eda_cutoff": min(design_cutoff, end).date().isoformat(),
            "country_series": len(panel.attrs["countries"]),
            "origins": [date.date().isoformat() for date, _ in schedule],
            "origins_by_split": {split: [date.date().isoformat() for date in dates]
                                 for split, dates in calendar.items()},
            "reporting_embargo_days": REPORTING_LAG_DAYS,
            "summary": safe_primary, "test_summary": safe_test,
            "diagnostics_by_origin": {
                origin.date().isoformat(): result["diagnostics"]
                for (origin, _), result in zip(schedule, results)
            },
            "numerical_gate": "pass" if passed else "hold",
            "release_gate": "hold",
            "release_gate_reason": "A research release also requires review of the regional notebook, model report and decision sensitivity evidence.",
            "elapsed_seconds": round(time.monotonic() - started, 2),
            "comet_experiment_url": experiment.url if experiment else None,
        }
        write_json(output / "run.json", metadata)
        (output / "model-report.md").write_text(
            "# Hierarchical Poisson baseline\n\n"
            f"Run {output.name} uses snapshot SHA-256 `{actual}` and reports confirmed "
            "country-level cases on their source dates. This is a retrospective "
            "single-vintage backtest using a seven-day reporting embargo. Source records "
            "may contain later revisions.\n\n"
            "The model partially pools country intercepts and uses a trailing seven-day "
            "case-rate feature. Predictive totals are summed within sampled paths. "
            "Intervention effects and costs are illustrative assumptions.\n\n"
            f"Numerical gate: **{metadata['numerical_gate']}**. Release gate: "
            f"**{metadata['release_gate']}**. {metadata['release_gate_reason']}\n\n"
            f"Sealed-test primary WIS per 100,000: {safe_test['wis_per_100k_primary']}. "
            "See summary.csv for counts and coverage by region and horizon, "
            "posterior_checks.csv for observed versus replicated training statistics, "
            "run.json for chain diagnostics, and the regional notebook for the "
            "forecast and sensitivity tables.\n",
            encoding="utf-8",
        )
        if experiment:
            experiment.log_metrics({k: v for k, v in safe_test.items() if v is not None})
            experiment.log_parameter("release_gate", metadata["release_gate"])
            experiment.log_asset(str(output / "summary.csv"))
            experiment.log_asset(str(output / "run.json"))
        print(f"Finished. Research release gate: {metadata['release_gate']}. Output: {output}", flush=True)
    finally:
        if experiment:
            experiment.end()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--expected-sha256", default=DEFAULT_SHA256)
    parser.add_argument("--output", default=str(PROJECT_ROOT / "artifacts/baseline"))
    parser.add_argument("--draws", type=int, default=2000)
    parser.add_argument("--tune", type=int, default=1500)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--origin", help="Run one historical issue date for a diagnostic smoke run")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--comet", action="store_true")
    args = parser.parse_args()
    if args.draws < 1 or args.tune < 1:
        parser.error("draws and tune must be positive")
    run(args)


if __name__ == "__main__":
    main()
