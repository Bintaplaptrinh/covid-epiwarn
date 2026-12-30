# WISE · improved regional count forecasts

WISE is the project's name for its second model. Start development after a reproducible baseline run exists. The course brief suggests time-varying parameters or spatial correlation as possible extensions. This design tests changes in reporting variability and a time-varying trend. The current country-level data support both without an external spatial data source. [Project brief, §5](../09_Canh_Bao_Dich_Benh.docx)

## Comparison contract

The reference is the pinned hierarchical Poisson baseline on the **same data version**. Reuse its country panel, reporting-delay assumption, fold origins, training cutoff, eligibility ledger, truth vintage, scoring rows, 7-/14-day sums, interval levels, macro weights and utility scenarios. Reconciling these keys precedes comparing scores. Both model tracks share a country's cadence status at the same origin and data vintage. [Baseline contract](baseline.md)

Keep the sealed period out of WISE design. Use the initial training prefix for exploratory plots and development folds for selecting candidate components. Record the candidate, priors, feature evidence, decision rule, release thresholds and baseline run ID before unlocking final scores. If the design team sees the baseline's sealed scores or truth-linked plots before this freeze, register a later untouched set of origins and evaluate both frozen models on it for promotion. The same rule applies after any redesign informed by sealed results. On a new data version, regenerate both models against the same manifest. Previously opened origins still serve as a regression comparison.

## Candidate ladder

Carry forward the population offset, partially pooled country intercepts and seven-day lagged mean in every variant. Compare these finite variants in order. Keep each fitted variant's development scores as an ablation table.

| Variant | Addition | Evidence to examine on development folds |
| --- | --- | --- |
| W1 | Replace the Poisson observation model with Negative Binomial NB2. Use one shared positive dispersion φ with log φ following Normal(log 10, 1). The conditional variance is μ + μ²/φ. | Check undercoverage on high-count days, zero frequency, variance-to-mean ratios and changes in interval width. |
| W2 | Add a shared week-level effect g(w) to the W1 log mean. Set the first observed calendar week's effect to zero. Let subsequent Monday-start week effects follow a Normal random walk with innovation standard deviation σ, with half-Normal(0.15) prior on σ. | Check if residual drift subsides across countries and whether accuracy holds at both horizons. Inspect g(w), σ and their uncertainty. |
| W3, conditional | Add a sum-to-zero weekday effect to W2. Give the underlying seven shared effects independent Normal(0, 0.2) priors and center them to identify the intercept. | Run only if daily reporting remains credible and weekday effects persist after controlling for recent trend. Determine whether weekday residuals and interval calibration improve. |

The seasonal evidence comes from the raw notebook and baseline residuals. For W3, record the seven weekday residual profiles from the first and second halves of the initial training prefix, after excluding weekly-batched periods. As a proposed screen, require the same weekday to rank among the two highest mean residual weekdays in both halves in at least three eligible countries. Confirm that the pattern survives removal of isolated catch-up spikes. A flagged weekly release schedule explains a reporting pattern and triggers the shared cadence rule. The initial training prefix is shorter than a year. Leave annual seasonal terms out of this first WISE comparison. [Raw EDA notebook](../notebooks/01_raw_eda.ipynb)

For W1–W3, use the baseline's priors for shared parameters and complete its prior and posterior predictive checks. Draw overdispersion at the observation level using the fitted NB2 distribution. For W2/W3, propagate each posterior draw's last weekly state forward, drawing a new innovation at each future Monday. All countries on that draw share the same week effect. Advance through the seven-day reporting gap, then generate the full 14-day forecast. Recompute the lagged mean using that simulated path at each step. Written tests should verify that the week transition is applied exactly once on a Monday, including when the transition falls inside the embargo.

Select the simplest eligible variant within **1% of the lowest eligible development WIS per 100,000**, using W1, W2, W3 as the simplicity order. If the best score is zero, choose the first tied zero in this order. Eligibility requires the baseline sampling and forecast-integrity checks, estimates at both horizons, and coverage of the same planned eligible rows. If no variant qualifies, complete the WISE experiment with a diagnostic report. Once frozen, refit the selected variant at each sealed origin using the original expanding-window rules.

## Evidence for a release decision

Join the baseline and frozen candidate on country, origin, horizon, target dates, data version and truth vintage. Write a row-level ledger of score differences and annotate missing truth, changed reporting cadence and abstentions. Keep an all-planned row count next to the matched denominator. A missing WISE prediction or failed diagnostic on an eligible baseline row cannot improve its score by removing that row.

Use the following **proposed project gates** for the first sealed comparison. They specify when a candidate is eligible for review and do not predict how it will perform.

| Gate | Required evidence |
| --- | --- |
| Fit and availability | All required fits pass the baseline diagnostics and all eligible rows have predictions from both versions. Across the sealed evaluation, at least three countries each contribute at least five scored origins at each horizon. Publish the breakdown for the entire country and territory ledger. |
| Forecast skill | The paired overall WIS per 100,000 is at least 5% lower than the baseline's, and the paired WIS at each horizon is no higher than the corresponding baseline value. When the overall baseline score is zero, keep the baseline and report absolute differences. |
| Calibration | For each horizon compare the macro-averaged empirical coverage of the central 80% interval against 0.80. The candidate's absolute coverage error may exceed the baseline error by at most 0.05. Report 50% and 95% coverage and mean widths alongside this gate. |
| Decision integrity | Use the identical action assumptions and cost grid. Recompute expected utilities from the candidate's saved posterior draws and confirm the selected action maximizes the stated utility. Show action changes by country, horizon and cost multiplier. |

If a gate fails, retain the incumbent release and publish the candidate's diagnostics and score deltas. Limited matched data produce an “insufficient evidence” outcome. For a pass, record the candidate's evidence with the baseline run ID and follow the release procedure. The 14-day windows overlap. Report how many origins have matched scores, and show the per-origin differences near a decision threshold. [MLOps handoff](mlops.md)

## Reporting and implementation checks

- Extend the regional reporting notebook with paired scores by country and horizon, an interval-versus-observation plot on shared axes, and a table of expected-utility action changes. Keep the fitted variant name, data version and scenario units visible. [Regional forecast notebook](../notebooks/regional_release_report.ipynb)
- Show the development ablation table, feature inclusion rationale and sealed-period results separately. Include a case where the models disagree, or record agreement on all evaluated rows. Persist predictions and utility results before rendering plots. [Report and artifact guidance](../reports/README.md)
- Exercise a declined seasonal feature, a one-region cadence failure, incomplete 14-day truth, a reversed quantile, a moved truth vintage and a missing paired prediction. The appropriate row status or release gate should identify each case. Re-running the same pinned input should reproduce the forecast summaries within the declared numerical tolerance.
