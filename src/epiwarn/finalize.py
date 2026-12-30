"""Render and verify a completed baseline run for research release."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pandas as pd

from .pipeline import PROJECT_ROOT, write_json
from .evaluate import summarize_scores


def execute_report(run_dir: Path) -> None:
    """Execute the regional notebook and export its result to HTML."""
    import nbformat
    from nbclient import NotebookClient
    from nbconvert import HTMLExporter

    source = PROJECT_ROOT / "notebooks" / "regional_release_report.ipynb"
    notebook = nbformat.read(source, as_version=4)
    original = os.environ.get("EPIWARN_REPORT_DIR")
    os.environ["EPIWARN_REPORT_DIR"] = str(run_dir)
    try:
        NotebookClient(
            notebook,
            timeout=600,
            kernel_name="python3",
            resources={"metadata": {"path": str(PROJECT_ROOT)}},
        ).execute()
    finally:
        if original is None:
            os.environ.pop("EPIWARN_REPORT_DIR", None)
        else:
            os.environ["EPIWARN_REPORT_DIR"] = original
    nbformat.write(notebook, run_dir / "regional_forecasts.ipynb")
    html, _ = HTMLExporter().from_notebook_node(notebook)
    (run_dir / "regional_forecasts.html").write_text(html, encoding="utf-8")


def evaluate_evidence(run_dir: Path, metadata: dict) -> tuple[list[str], dict]:
    """Verify diagnostics, scored country coverage, decisions, and outputs."""
    failures = []
    facts = {}
    if metadata.get("numerical_gate") != "pass":
        failures.append("Numerical model gate did not pass.")
    diagnostics = metadata.get("diagnostics_by_origin", {})
    if not diagnostics or not all(
        isinstance(item, dict)
        and (item.get("healthy") is True or item.get("reason") == "no_eligible_regions")
        for item in diagnostics.values()
    ):
        failures.append("At least one required sampler diagnostic is unhealthy or missing.")

    scores = pd.read_csv(run_dir / "scores.csv")
    required = {"split", "country_code", "horizon", "status", "truth_status"}
    if not required.issubset(scores.columns):
        raise ValueError("Scoring output lacks columns required for the evidence floor")
    test_rows = scores.loc[scores["split"].eq("test")]
    test_summary, _ = summarize_scores(test_rows)
    test_summary.to_csv(run_dir / "test_summary.csv", index=False)
    test = test_rows.loc[
        test_rows["status"].eq("issued")
        & test_rows["truth_status"].eq("scored")
    ]
    counts = test.groupby(["country_code", "horizon"]).size().unstack(fill_value=0)
    eligible = counts.reindex(columns=[7, 14], fill_value=0).ge(5).all(axis=1)
    facts["countries_with_five_test_origins_per_horizon"] = int(eligible.sum())
    if facts["countries_with_five_test_origins_per_horizon"] < 3:
        failures.append("Fewer than three countries have five scored test origins at each horizon.")

    if "coverage_80" not in test:
        failures.append("Empirical 80% interval coverage is missing.")
    else:
        country_coverage = test.groupby(["horizon", "country_code"])["coverage_80"].mean()
        horizon_coverage = country_coverage.groupby("horizon").mean()
        facts["coverage_80_macro_by_horizon"] = {}
        for horizon in (7, 14):
            value = horizon_coverage.get(horizon, np.nan)
            value = float(value) if np.isfinite(value) else None
            facts["coverage_80_macro_by_horizon"][str(horizon)] = value
            if value is None or value < 0.5:
                measured = "unavailable" if value is None else f"{value:.1%}"
                failures.append(
                    f"{horizon}-day macro 80% interval coverage is {measured}; "
                    "the research release floor is 50%."
                )

    decisions = pd.read_csv(run_dir / "decisions.csv")
    required = {
        "country_code", "origin", "horizon", "cost_multiplier",
        "action", "expected_utility", "selected",
    }
    if decisions.empty or not required.issubset(decisions.columns):
        failures.append("Decision sensitivity evidence is missing.")
    else:
        priority = {"monitor": 0, "low": 1, "high": 2}
        invalid = 0
        keys = ["country_code", "origin", "horizon", "cost_multiplier"]
        for _, group in decisions.groupby(keys, dropna=False):
            chosen = group.loc[group["selected"].eq(True)]
            ordered = group.sort_values("action", key=lambda values: values.map(priority))
            if (
                len(group) != 3
                or set(group["action"]) != set(priority)
                or len(chosen) != 1
                or not np.isfinite(group["expected_utility"]).all()
                or chosen.iloc[0]["action"]
                != ordered.loc[ordered["expected_utility"].idxmax(), "action"]
            ):
                invalid += 1
        facts["decision_scenarios"] = decisions.groupby(keys, dropna=False).ngroups
        facts["invalid_decision_scenarios"] = invalid
        if invalid:
            failures.append(f"{invalid} decision scenarios fail action or tie checks.")

    for name in (
        "regional_forecasts.ipynb", "regional_forecasts.html",
        "calibration.png", "forecasts.png", "sensitivity.png",
        "posterior_checks.csv", "prior_checks.csv",
    ):
        path = run_dir / name
        if not path.is_file() or path.stat().st_size == 0:
            failures.append(f"Required evidence is missing: {name}.")

    if (run_dir / "prior_checks.csv").exists():
        prior = pd.read_csv(run_dir / "prior_checks.csv")
        facts["prior_max_overflow_fraction"] = float(prior["overflow_fraction"].max())
        facts["prior_max_extreme_fraction"] = float(prior["total_21d_above_1e9_fraction"].max())
        facts["prior_min_extreme_fraction"] = float(prior["total_21d_above_1e9_fraction"].min())
    return failures, facts


def write_report(run_dir: Path, metadata: dict, failures: list[str], facts: dict) -> None:
    """Write a compact model and decision report from the saved evidence."""
    gate = "hold" if failures else "pass"
    split = metadata.get("test_summary", {})
    prior_overflow = facts.get("prior_max_overflow_fraction")
    prior_min = facts.get("prior_min_extreme_fraction")
    prior_max = facts.get("prior_max_extreme_fraction")
    coverage = facts.get("coverage_80_macro_by_horizon", {})
    coverage_7 = coverage.get("7")
    coverage_14 = coverage.get("14")
    coverage_text = (
        f"{coverage_7:.1%} for 7 days and {coverage_14:.1%} for 14 days"
        if coverage_7 is not None and coverage_14 is not None
        else "unavailable for at least one horizon"
    )
    prior_text = (
        f"Across country and initial-history scenarios, the fraction of 21-day "
        f"prior simulations above one billion reported cases ranged from "
        f"{prior_min:.2%} to {prior_max:.2%}. The maximum numerical overflow "
        f"fraction was {prior_overflow:.2%}. These prior tails merit review; "
        f"the recorded project release gate has no numerical prior-tail cutoff."
        if prior_min is not None and prior_max is not None and prior_overflow is not None
        else "Prior predictive check data were unavailable."
    )
    reasons = "\n".join(f"- {item}" for item in failures) or "- Required evidence checks passed."
    scope = "the country series and dates listed in this run's saved artifacts"
    if metadata.get("study_start") and metadata.get("snapshot_end"):
        scope = (f"{metadata['country_series']} country or territory series in the snapshot "
                 f"dated {metadata['study_start']} through {metadata['snapshot_end']}")
    text = f"""# Hierarchical Poisson baseline report

This retrospective study evaluates reported-case forecasts across {scope}.
It fits a partially pooled Poisson
model with population exposure and a trailing seven-day case-rate feature.
Each Sunday origin uses reports through seven days earlier. A single downloaded
snapshot cannot recreate historical publication and revision times.

## Evidence and research release

The numerical gate is **{metadata.get('numerical_gate', 'unknown')}**.
The research release gate is **{gate}**.

{reasons}

{facts.get('countries_with_five_test_origins_per_horizon', 0)} countries have
at least five scored test origins for both horizons. The combined test weighted
interval score per 100,000 is {split.get('wis_per_100k_primary')}.
See test_summary.csv for country, horizon, coverage and forecast availability
in the held-out period. The regional notebook displays the same test-only
summary. summary.csv combines development and test periods. scores.csv retains
the split for each individual forecast.

The macro-averaged 80% interval coverage is {coverage_text}. This project
holds research release if it is below 50% for either horizon. This conservative
floor was chosen after observing the initial test coverage. It is a practical
release criterion and does not establish statistical calibration.

## Prior and posterior checks

{prior_text}

The prior predictive experiment uses the configured priors and simulated paths.
Its full country-by-scenario table is prior_checks.csv. The sampler diagnostics
are in run.json and the observed-versus-replicated training statistics are in
posterior_checks.csv. The visualized results and score denominators are in
regional_forecasts.html.

## Decisions

The decision component uses scenario assumptions for the reduction in reported
case workload and intervention cost. These values do not estimate causal
effects. The full expected-utility table is decisions.csv and the reference
scenario and cost sensitivity are visualized in sensitivity.png.

The data SHA-256 is {metadata.get('data_sha256', 'unknown')}. The model
configuration and sampler seeds are saved in identity.json and run.json.
"""
    (run_dir / "model-report.md").write_text(text, encoding="utf-8")


def log_comet(run_dir: Path, metadata: dict) -> None:
    """Resume the existing experiment and upload only selected report assets."""
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env", override=False)
    if not os.environ.get("COMET_API_KEY"):
        raise RuntimeError("COMET_API_KEY is required to log final report assets")
    experiment_url = metadata.get("comet_experiment_url")
    if not experiment_url:
        raise RuntimeError("This run has no recorded Comet experiment URL")
    parsed = urlparse(experiment_url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("The saved Comet experiment URL is invalid")
    experiment_key = parsed.path.rstrip("/").split("/")[-1]
    if not experiment_key:
        raise ValueError("The saved Comet URL does not include an experiment key")

    import comet_ml

    experiment = comet_ml.ExistingExperiment(
        previous_experiment=experiment_key,
        log_code=False, log_graph=False, auto_param_logging=False,
        auto_metric_logging=False, parse_args=False, auto_output_logging=None,
        log_env_details=False, log_env_gpu=False, log_env_host=False,
        log_env_cpu=False, log_env_network=False, log_env_disk=False,
        log_git_metadata=False, log_git_patch=False, auto_log_co2=False,
        display_summary_level=0,
    )
    try:
        for name in ("calibration.png", "forecasts.png", "sensitivity.png"):
            path = run_dir / name
            if path.is_file():
                experiment.log_image(str(path), name=path.stem)
        for name in ("model-report.md", "posterior_checks.csv", "prior_checks.csv"):
            path = run_dir / name
            if path.is_file():
                experiment.log_asset(str(path))
        experiment.log_parameter("research_release_gate", metadata["release_gate"])
    finally:
        experiment.end()


def finalize(run_dir: Path, comet: bool = False) -> dict:
    """Render, check, and record a release decision for one completed run."""
    run_dir = Path(run_dir).resolve()
    metadata_path = run_dir / "run.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["release_gate"] = "hold"
    metadata["release_gate_reason"] = "Report finalization is in progress."
    write_json(metadata_path, metadata)
    try:
        execute_report(run_dir)
        failures, facts = evaluate_evidence(run_dir, metadata)
        write_report(run_dir, metadata, failures, facts)
        metadata["release_gate"] = "hold" if failures else "pass"
        metadata["release_gate_reason"] = (
            " ".join(failures) if failures else "All numerical and reporting evidence checks passed."
        )
        metadata["finalization"] = facts
        report_source = PROJECT_ROOT / "notebooks" / "regional_release_report.ipynb"
        metadata["finalization_provenance"] = {
            "finalizer_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "report_notebook_source_sha256": sha256(report_source.read_bytes()).hexdigest(),
            "executed_report_notebook_sha256": sha256(
                (run_dir / "regional_forecasts.ipynb").read_bytes()
            ).hexdigest(),
        }
        write_json(metadata_path, metadata)
        if comet:
            log_comet(run_dir, metadata)
    except Exception as error:
        metadata["release_gate"] = "hold"
        metadata["release_gate_reason"] = f"Report finalization failed: {type(error).__name__}"
        write_json(metadata_path, metadata)
        raise
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=PROJECT_ROOT / "artifacts" / "baseline")
    parser.add_argument("--comet", action="store_true", help="Resume the run's Comet experiment")
    args = parser.parse_args()
    metadata = finalize(args.run_dir, comet=args.comet)
    print(f"Research release gate: {metadata['release_gate']}")
    print(f"Reason: {metadata['release_gate_reason']}")


if __name__ == "__main__":
    main()
