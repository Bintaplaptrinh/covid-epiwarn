# COVID EpiWarn

This project forecasts reported COVID-19 cases by country for the next 7 and 14 days. It uses posterior predictive draws to compare hypothetical intervention levels under different cost assumptions. The first milestone is the Bayesian baseline in the course brief. WISE is a second model evaluated against that baseline.

**Current state.** The baseline reads a verified snapshot, executes raw EDA, fits the hierarchical Poisson model, evaluates rolling historical forecasts, and creates regional and intervention-sensitivity results. The EDA and regional forecast notebooks contain executable analysis. The WISE model remains a later experiment.

## Pilot notebooks · 2021–2022

Run [02 Static](notebooks/02_regional_forecasts.ipynb) and [03 Dynamic](notebooks/03_dynamic_state_space.ipynb), then [04 Bayesian alerts](notebooks/04_bayesian_decision_threshold.ipynb) and [05 Growth](notebooks/05_growth_probability.ipynb). These share [the five-country calendar](SPEC.md#matched-notebook-experiment--20212022) and write to `artifacts/pilot_weekly_2021_2022`. Run `python -m epiwarn.pilot` to precompute missing dynamic fits in parallel. The full release workflow uses a separate [regional report](notebooks/regional_release_report.ipynb).

## Run the baseline

Use Python 3.12–3.14 from the repository root. The raw snapshot in `dataset/07dec20267/compact.csv` is verified against its known SHA-256 before it is read.

```powershell
python -m pip install -e ".[dev]"
python -m pytest
python -m epiwarn.pipeline --draws 2000 --tune 1500 --output artifacts/my-baseline --comet
python -m epiwarn.finalize --run-dir artifacts/my-baseline --comet
```

The full run executes the EDA notebook first, then evaluates a weekly calendar derived from the registered country and territory panel. The bundled snapshot has 333 planned origins. The baseline fits four chains wherever eligibility permits. The finalization step executes the regional notebook, checks calibration and reporting evidence, and saves the rendered report. It reads forecasts, scoring and decision tables from `artifacts/baseline` by default. Use `EPIWARN_REPORT_DIR` to select another run directory. Choose a new output directory for the full-snapshot run. [Regional notebook](notebooks/regional_release_report.ipynb)

For a short diagnostic run on the bundled data, provide `--origin 2023-01-01 --draws 40 --tune 40 --output artifacts/smoke`. The sampler's diagnostic gate remains on hold when evidence is insufficient. A stopped full run can resume with the same command plus `--resume`, provided its data, source and dependency fingerprint still match.

To create the latest completed Sunday issue from the registered snapshot, run `python -m epiwarn.current --output artifacts/my-current`. The resulting country ledger includes explicit abstentions when recent reports or training history are insufficient. The historical evaluation and current issue both need to pass their checks before the GitHub workflow publishes a bundle.

## Where to start

1. Read the [project specification](SPEC.md) and the [data inventory](dataset/README.md).
2. Explore the [raw EDA notebook](notebooks/01_raw_eda.ipynb). It uses the full snapshot for descriptive annual seasonality and recurrence, with a separate training-window analysis for the baseline's preprocessing and feature decisions.
3. Review the [baseline](docs/baseline.md) and the [regional forecast notebook](notebooks/regional_release_report.ipynb).
4. Use the [WISE specification](docs/wise.md) for the next experiment. Reuse the baseline's frozen evaluation design and report the paired results even if the baseline wins.
5. Register new immutable snapshots in `dataset/manifest.json`. A change merged to `main` triggers the [GitHub training workflow](.github/workflows/README.md) after its checks. The inherited snapshot requires a hosted URI and GitHub requires an Actions secret before the hosted run can complete.

## Repository map

| Location | What to find here |
| --- | --- |
| [SPEC.md](SPEC.md) | Deliverables, stage boundaries and milestone acceptance |
| [09_Canh_Bao_Dich_Benh.docx](09_Canh_Bao_Dich_Benh.docx) | Original Vietnamese course brief |
| [dataset/](dataset/README.md) | Snapshot inventory and raw field mapping. The local CSV stays at `dataset/07dec20267/compact.csv` |
| [notebooks/](notebooks/01_raw_eda.ipynb) | Raw EDA first, then regional predictions and decisions |
| [docs/](docs/baseline.md) | Baseline, WISE and MLOps specifications |
| [configs/](configs/README.md) | Planned experiment settings and what each file controls |
| [src/epiwarn/](src/epiwarn/README.md) | Planned source files and their input/output contracts |
| [tests/](tests/README.md) | Verification cases for the coding model |
| [reports/](reports/README.md) | Model report, forecast and decision output requirements |
| [.github/workflows/](.github/workflows/README.md) | Planned GitHub Actions jobs, triggers and dependencies |
| [.agent/](.agent/skills/epiwarn-project/SKILL.md) | Project skill, [handoff notes](.agent/notes/handoff.md) and [references](.agent/references/sources.md) |

## Comet

Use `--comet` to read `COMET_API_KEY` from the ignored project-root `.env` and log experiment parameters, diagnostics and summary data. On GitHub, the trusted training job reads an Actions secret with the same name. The optional `COMET_WORKSPACE` and `COMET_PROJECT_NAME` environment variables select the destination. [Environment template](.env.example) · [Experiment and release guide](docs/mlops.md)
