# Baseline · hierarchical forecasts of reported cases

Run this model first. Its deliverable is a regional forecast and an intervention-cost analysis across the registered history of daily country and territory reports. The course brief permits hierarchical Poisson or Negative Binomial counts, requires 7–14-day forecasts, and asks for a notebook with a predictive map or regional table. The Poisson baseline uses the table option. [Original project brief, §§3–5](../09_Canh_Bao_Dich_Benh.docx)

## Data and forecast target

Use the registered snapshot of `compact.csv`. Take `code` as the country identifier, `country` as the display name, `date` as the source calendar date, `new_cases` as the count and `population` as the exposure. Interpret the outcome as cases recorded against the source date. The file provides country-level observations, including Vietnam. A regional table therefore contains countries. [Dataset inventory](../dataset/README.md)

Use the entire date range of the registered country and territory panel. Include every source series with a location code and a populated continent, including source-specific country codes such as `OWID_KOS`. The raw inventory retains aggregate rows. The forecast ledger retains every country and territory series even where dates are missing or reporting cadence changes. Save the panel bounds, cohort rule, cadence rule and split dates with the run.

1. Inspect the raw snapshot before preprocessing. Use the full timeline for descriptive coverage, cadence and recurrence analyses. Use the initial training prefix for feature and cadence design and the development folds for tuning. Repeat the inspection for each version. [Raw EDA notebook](../notebooks/01_raw_eda.ipynb)
2. Within each country, reconstruct the daily date index and distinguish an absent row, an empty value, an explicit zero and a revision. A valid daily target is finite, integral and nonnegative. Keep source values for audit. Quarantine duplicate keys, negative corrections and fractional targets from fitting and scoring, with reason and date. Use known positive population from the training prefix and freeze that value per country and origin for offsets and scoring.
3. Screen daily reporting at each forecast origin. Use the last eight **complete Monday–Sunday weeks** through the data cutoff. Require all eight weeks to contain seven valid counts, and at least six weeks to have positive reports on four or more distinct weekdays. Require the seven counts immediately before the simulation starts to be valid. For a historical training response on day t, evaluate the same cadence rule using the eight complete weeks ending strictly before t. If t is a Sunday, the most recent such week ended the previous Sunday. Record the first usable day per country, each failed check and the affected dates.
4. Require at least 84 eligible training responses with complete lag features per country by the fold's data cutoff. Mark a country with shorter history as `insufficient_history`. If fewer than two countries qualify for fitting, record an insufficient-data run for that origin. Training history from a qualified country can contribute to pooling even when that country fails the current issue-date cadence check.
5. An intermittent, sparse or weekly-batched series receives a status and an empty daily forecast. Preserve its table row. A later model can use week-ending reported totals and issue one- and two-week cumulative forecasts under a separately registered target. Never distribute a weekly total across invented daily observations.

For an end-of-day forecast origin **O**, an output trajectory covers O+1 through O+14. The two primary targets are the **sum** of days 1–7 and the **sum** of days 1–14. Retain simulated daily counts as well. One scoring row identifies a data version, country, origin, horizon, inclusive target dates and truth vintage.

## Reporting lag and backtest

The first snapshot lacks per-observation publication timestamps and a history of releases. Use **L = 7 calendar days** as a declared reporting-delay assumption. Each fold uses all eligible history through **C = O − L**, inclusive. Simulate from C+1 through O+14, carrying the simulated counts through the unobserved gap. Discard gap days before computing target totals. Label estimates *retrospective, single-vintage*. Earlier records may incorporate later revisions.

| Purpose | End-of-day origins | Use |
| --- | --- | --- |
| Initial EDA and prior design | From the first source date through the end of the 20th full Monday–Sunday week | Allow eight cadence weeks followed by 84 potential training responses. Per-country eligibility still depends on available reports. |
| Development | The first Sunday after the initial cutoff, then weekly for up to 26 origins | Expand the training prefix, perform posterior checks and compare design variants. For shorter snapshots, use half the origins remaining after the split gap, rounded down with a minimum of one development origin when a calendar exists. |
| Evaluation | After skipping two Sundays, every remaining Sunday with a 14-day target ending on or before the snapshot's last date | By the first evaluation cutoff the last development target has matured under the embargo. Freeze settings before scoring and save predictions, scores and diagnostics. |

The bundled snapshot yields an initial EDA cutoff of 2020-05-24, 26 development origins from 2020-05-31 through 2020-11-22, and 307 evaluation origins from 2020-12-13 through 2026-10-25. These are planned origins. Eligibility and complete truth determine which rows can be forecast and scored. Dates already inspected in the pilot or descriptive EDA serve as retrospective comparison evidence.

At each origin, refit on data available by that fold's cutoff. Later sealed folds may consume earlier dates in the sealed period as they mature under this rule. Features, priors, eligibility rules and other tuning decisions remain frozen. Require all H calendar-date targets to be valid before scoring horizon H. One missing day invalidates that total. Log pending, invalid and eligible denominators separately. Retain a forecast already issued if the source changes cadence during its target window, and annotate the subsequently observed change in evaluation. Register new data snapshots separately so historical scores can be reproduced.

## Count model and posterior draws

For country r on day t, let P be its fold-frozen population and x be the natural logarithm of one plus the mean daily cases per 100,000 over days t−7 through t−1. Construct x within each country from a complete trailing window. Fit the following model on valid dates under the training cadence rule.

| Quantity | Specification |
| --- | --- |
| Likelihood | y(r,t) follows Poisson with mean μ(r,t). |
| Mean | log μ(r,t) = log(P / 100,000) + α + u(r) + β x(r,t). |
| Pooling | u(r) = τ z(r), with independent standard Normal z(r). τ has a half-Normal prior with scale 1. |
| Shared effects | Proposed priors are Normal(0, 1.5) on α and Normal(0.8, 0.35) on β truncated to [0, 1]. The bounded slope stabilizes iterative multi-step simulation. |

Check prior predictive daily counts at countries with sufficient initial training history and against the training distribution of x. Inspect simulated 21-day paths, including zero-history starts and high training-era rates. Record any prior adjustment during development and freeze it before final scoring. For a reference fit use four independently seeded MCMC chains. Require finite predictions, zero post-warmup divergences, rank-normalized R-hat below 1.01 and bulk/tail effective sample sizes of at least 400 for fitted scalar parameters. Store chain seeds, warmup, draws, sampler settings and diagnostics. An unhealthy fit remains available for diagnosis. [Stan diagnostics](https://mc-stan.org/learn-stan/diagnostics-warnings.html)

For each posterior draw, retain the same regional and shared parameter draws across the whole path, sample a new Poisson count each day and update the next day's trailing mean with that path's counts. Sum counts **within each draw** for both target windows before extracting quantiles. Produce the median, mean and central 50%, 80% and 95% predictive intervals. In posterior predictive checks, compare observed and replicated training zeros, variance relative to mean, upper tails and weekday patterns per country. Record reasons Poisson may understate uncertainty for WISE to investigate. [Stan predictive checks](https://mc-stan.org/docs/stan-users-guide/posterior-predictive-checks.html)

## Scoring contract shared by both versions

For each scoring row, compute the weighted interval score (**WIS**) on that region's H-day total. Take the absolute difference between its observed total and predictive median and assign this term weight 0.5. For a central interval [l,u] with omitted probability α, its interval score equals the width plus 2/α times the distance of the observation outside the interval. Give each interval score weight α/2 for α in {0.50, 0.20, 0.05}. Divide the weighted sum of the four terms by 3.5 and multiply by 100,000/P for the primary score per 100,000 people. A lower score is better. [Bracher et al., evaluating epidemic forecasts](https://journals.plos.org/ploscompbiol/article?id=10.1371%2Fjournal.pcbi.1008618)

Average eligible origin scores **within each country and horizon**. Then average countries equally for each horizon and give the two horizon means equal weight for the primary summary. Also show country/horizon counts, count-space median MAE, signed bias (forecast median minus observed total), empirical interval coverage, mean interval widths and the proportion of planned forecasts issued and scored. Coverage uses the fraction of observations within both endpoints inclusive. Overlapping 14-day windows share target dates. Preserve the origin list for paired comparisons.

## Expected utility of an intervention

Use the status-quo predictive path as the illustrative reference workload for each eligible region and horizon. The following scenario inputs make the assignment reproducible. They are assumed values for a decision exercise and have no estimated causal interpretation.

| Scenario action | Assumed proportional reduction e | Assumed cost c in case-equivalent units per 100,000 per seven days |
| --- | ---: | ---: |
| Monitor | 0.00 | 0 |
| Low intervention | 0.10 | 2 |
| High intervention | 0.25 | 8 |

For a draw with H-day total S, compute incremental utility per 100,000 as **e × S × 100,000/P − k × c × H/7**. Take the posterior mean for each action and choose the maximum, breaking ties in favor of the lower intervention. Report all expected utilities, the selected action and the interval of incremental utility relative to monitoring. Apply cost multipliers k = 0.5, 1 and 2 to the same draws. Identify countries or horizons whose decision changes. As a numerical check, at a seven-day mean of 30 cases per 100,000 and k = 1, utilities are 0, 1 and −0.5, so the low scenario wins. Keep scenario decisions in the project report.

## Baseline completion

During the first implementation run, the central 80% prediction intervals covered almost none of the held-out reported totals. A provisional research-release check now requires macro-averaged 80% interval coverage of at least 50% separately for each horizon, in addition to the checks below. This permissive floor was chosen after observing that first run and is a practical minimum for releasing this baseline, not a pre-registered statistical test. Keep its timing visible when comparing later models. The diagnostic run and all its scores remain available if the check fails.

The coding model should be able to reproduce the following evidence from the pinned release.

- An immutable run record with data, code and config versions, fold manifest, cutoff checks, cadence ledger, posterior diagnostics and scored-row denominators. A change to observations after C leaves that origin's features and forecasts reproducible with the same seed.
- A table of posterior predictions for every eligible country, plus the status for each abstention. For every draw, the 14-day sum includes the seven-day sum and is at least as large. Quantiles are ordered, and invalid truth remains visibly unscored.
- A report describing the hierarchy, the meaning of a reported case, fit and calibration, retrospective lag assumptions and utility sensitivity. The reporting notebook reads the stored forecast table and outputs from the same run. [Regional forecast notebook](../notebooks/regional_release_report.ipynb) · [Report and artifact guidance](../reports/README.md)
- For the first baseline research release, all required fits must pass sampling and forecast-integrity checks and the sealed evaluation must include at least three countries with five or more scored origins each at both horizons. Publish the calibration report with interval coverage and widths, plus the decision-sensitivity evidence. Insufficient evidence yields a diagnostic run. These gates let the baseline qualify independently and become the fixed comparator for the WISE development run. [MLOps handoff](mlops.md)
