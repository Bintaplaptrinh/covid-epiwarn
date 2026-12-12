# Bayesian early warning for reported COVID-19 cases

For each eligible country and forecast origin, estimate how many confirmed cases will be **reported** over the next 7 and 14 calendar days. Show the predictive uncertainty and the preferred action under a stated economic-cost scenario. A reader must be able to trace a forecast, cost assumption and decision back to one data version, model configuration and code revision.

## Scope and source requirements

| Course brief | Baseline deliverable | Evidence of completion |
| --- | --- | --- |
| §3. Public daily data by region over 1–2 years, Vietnam if available | Country-level study across the supplied OWID-format snapshot, including Vietnam and other country or territory series | Data card identifies the exact bytes, dates, region codes, coverage and exclusions |
| §4.1–4.3. Hierarchical count model, reporting lag, regional features | Partially pooled Poisson baseline with an observation policy for reporting delays and a documented population exposure | Model report describes likelihood, priors, dependence, features, cutoff policy and diagnostic results |
| §4.4. Regional 7–14-day posterior predictions | Daily posterior predictive paths aggregated within each draw to 7- and 14-day regional totals | Forecast notebook displays a regional table with dates, counts and predictive intervals |
| §4.5, §5.1 and §5.3. Bayesian decision and cost sensitivity | Compare expected utilities for distinct intervention levels across a declared range of costs | Per-action utility table, selected action and sensitivity plot with documented units and assumptions |
| §5.2. Predictive map or regional table | Use a table as the baseline presentation | Every displayed value can be reconciled to the saved forecast or decision output |
| Suggested extension | WISE tests a time-varying model with overdispersion and evidence-based recurrence terms | Paired comparison and ablation on the baseline evaluation contract |

The project covers the entire registered snapshot. The bundled version spans 2020-01-01 through 2026-11-08. Inventory every source location and assess every country or territory series for forecast eligibility at each weekly origin. Derive the initial EDA cutoff and backtest calendar from snapshot coverage. Each origin uses the full available history through its seven-day reporting embargo and evaluates both horizons where eligible. For later snapshots, recompute the calendar, compare revisions on common forecast keys and prepare a separately dated batch issue. [Baseline](docs/baseline.md) · [WISE](docs/wise.md)

The course sheet supplies the scientific requirements. The user's additional requirements are raw EDA before preprocessing, baseline first, a GitHub data-version loop, Comet visualization, and a description-only handoff. [Original brief](09_Canh_Bao_Dich_Benh.docx) · [Source notes](.agent/references/sources.md)

## Stage contracts

| Stage | Input | Deliverable and condition to advance |
| --- | --- | --- |
| 1. Identify raw bytes | Local CSV or verified download for a named version | Record version, SHA-256 and size. Preserve source counts, country names, blanks and zeros. Reject a size or digest mismatch before analysis. |
| 2. Explore raw data | Verified raw bytes, declared study design and development cutoff | Execute the raw EDA notebook before generating a cleaned dataset. Return coverage, duplicate and revision checks, cadence evidence, recurrence candidates and a decision for each. Keep outcome-guided choices inside training history. |
| 3. Preprocess by origin | EDA decisions, roster, split calendar and lag policy | Emit one regional calendar with observed, missing, revised and eligible statuses. Derive historical features using only data available by the origin's cutoff. Preserve an audit of included and excluded rows. |
| 4. Fit and evaluate baseline | Fold-specific inputs, labels scored after they mature, frozen configuration | Produce diagnostic evidence, posterior predictive summaries, paired regional outcomes and the utility study. Save run identity and sample sizes even for an unsuccessful fit. |
| 5. Deliver baseline | Verified baseline outputs and figures | Complete the regional notebook and model report. Register the first reproducible baseline result before enabling WISE. Baseline acceptance and release are separate decisions. |
| 6. Evaluate WISE | Accepted baseline evaluation contract and matched forecast origins | Estimate the incremental value of each change. Log paired results and apply the declared comparison rules. Retain the incumbent if the evidence is insufficient. |
| 7. Repeat for a data version | A new immutable snapshot registered on GitHub | Verify, profile, preprocess, train and evaluate; promote a passing batch release. Reconcile earlier predictions with newly available labels and record missing or revised outcomes. |

The downstream product is a **versioned batch forecast bundle** that can be opened as a regional table or notebook. The intervention component is a scenario analysis. Its efficacy and cost inputs are declared assumptions, and every suggested level must carry its scenario identifier. [Output contracts](reports/README.md)

## Time, geography and lineage

- Identify a country by its source code and confirm the code-to-country mapping against the inventory. Exclude aggregates explicitly. Use `date` as the source's reporting date. Province-level evaluation would require another source.
- Distinguish four times in every backtest or release: source observation date, forecast origin, latest usable report date and snapshot acquisition time when known. A single downloaded vintage supports retrospective evaluation with a lag assumption. Actual as-of reporting delays require historical vintages.
- Record the cohort rule, observation policy, development and evaluation origins, and model-selection rule before examining evaluation scores. Treat dates already examined during earlier work as retrospective evidence. Keep the original forecast and its training digest when a later release provides revised labels.
- Use the same unit and support in training, prediction, scoring and utility. A predictive interval on the 14-day total comes from summing each simulated daily path before summarizing across draws.
- Keep enough lineage to identify a run by snapshot digest, code revision, configuration digest and model track. A figure, Comet experiment and released bundle should all resolve to the same run. [MLOps contract](docs/mlops.md)

## Milestone acceptance

| Milestone | A reviewer should be able to demonstrate |
| --- | --- |
| Raw EDA | Open the notebook against an untouched snapshot, identify a reporting cycle and explain the evidence required to accept a seasonal feature. Inspect the training cutoff and the list of unresolved data issues. |
| Baseline | Reproduce a 7- and a 14-day regional forecast and a decision row from a named run. Recover the selected action from the displayed expected utilities; inspect how it changes as costs vary. |
| GitHub loop | Pass a fixture-based code PR check. Register new data on the default branch, observe the full baseline path, retry the same run without duplicating a release, and demonstrate that a corrupted snapshot leaves the incumbent usable. |
| WISE | Reproduce the baseline comparison on common country-origin-horizon keys, including coverage, interval quality, excluded labels and the recorded promotion decision. |

For implementation order and ownership by file, start with the [agent handoff](.agent/notes/handoff.md). Fixtures and replay checks are specified in [tests/README.md](tests/README.md).

[Đối chiếu yêu cầu của giảng viên và kế hoạch sáu thí nghiệm](docs/ke-hoach-thuc-nghiem.md)
