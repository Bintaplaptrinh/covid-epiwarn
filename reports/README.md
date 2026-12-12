# Forecast and decision outputs

Keep human-authored reporting requirements here. A completed local run writes its generated tables, figures, executed notebooks and provenance to `artifacts/<run_id>/`. Hosted release bundles preserve the same relationships. The reporting notebook reads one bundle at a time. [Regional forecast notebook](../notebooks/02_regional_forecasts.ipynb)

## Minimum contents of a run

| Proposed file | Grain and required information |
| --- | --- |
| `run.json` | One run. Include the code revision, training snapshot ID and SHA-256, configuration and lock digests, model variant, seeds, snapshot date bounds, issue date or resolved origins by split, cutoff policy, artifact checksums and Comet experiment reference when tracked. Identify historical replays. |
| `eda.html` | Raw data inventory, cutoff used for discovery, coverage and reporting-cadence evidence, repeat-feature decisions, exclusions and unresolved questions. |
| `eligibility.csv` | One country or territory per origin. Include source dates, usable-through date, data completeness, cadence result, issue or abstention status and reason. Retain the snapshot's entire country and territory roster. |
| `posterior/` | Fitted model, preprocessing state and posterior predictive draws or a reproducible draw artifact. Preserve the draw ID across simulated dates so totals at both horizons can be reconstructed. |
| `forecasts.csv` | One row per model, country, origin and horizon. Include `run_id`, country code/name, inclusive target start/end, status, units, frozen population, predictive mean, median and bounds of the 50%, 80% and 95% intervals. Use empty prediction fields for an abstention. |
| `scores.csv` | One row per issued forecast key and truth vintage. Include maturity/completeness, observed total if scorable, absolute error, signed bias, weighted interval score and interval coverage indicators. Keep the prediction immutable as outcome vintages accumulate. |
| `summary.csv`, `test_summary.csv` | Country and horizon metrics. The first pools development and test origins. The second contains the held-out test origins only. |
| `decisions.csv` | One row per forecast key, scenario and candidate action. Include effectiveness, cost and units, cost multiplier, expected incremental utility, uncertainty and selected-action flag. An ineligible forecast has an explicit decision status. |
| `model-report.md` | Scientific interpretation, diagnostics, evaluation and sensitivity analysis, plus links to the rendered regional notebook, underlying tables and figures. A WISE report links its baseline run and paired comparison. |

## What the reader should see

1. **Scope and reliability.** Name the source snapshot, target definition, geography, dates and forecast horizons. State how many region/origin rows were proposed, issued and scored. Describe batching, lag assumptions and vintage limitations.
2. **Model and predictive checks.** Explain partial pooling, exposure and the generative assumptions for the selected track. Show sampler diagnostics and at least one observed-versus-replicated discrepancy from training. Plot forecast totals against matured reports with units and interval levels.
3. **Regional results.** Give a country-by-horizon table for a named origin. Mark abstentions, missing labels and historical replays. Make the unscored forecast recognizable when labels have yet to mature.
4. **Decision analysis.** For a specific row, show the expected utility of every action at the reference cost. Plot the preferred action and utility across the cost grid. Identify a switch in action where one occurs, or state that the choice is stable across the tested range. Cite the scenario assumptions.
5. **Comparison.** For WISE, report matched origins, denominators, interval accuracy, coverage and the decision rule for promotion. Include the outcome for added seasonality or recurrence terms and the complete baseline-only results. [Baseline](../docs/baseline.md) · [WISE](../docs/wise.md)
