# Source file handoff

The baseline implementation uses the modules below from both local runs and GitHub Actions. The WISE model remains a planned extension.

| File | Input → output | Responsibility |
| --- | --- | --- |
| `snapshot.py` | Version record and CSV → country and territory panel | Check byte identity and required fields. Derive the cohort from source location metadata and preserve available dates, blanks and invalid target flags. |
| `notebooks/01_raw_eda.ipynb` | Raw snapshot and discovery cutoff → quality tables, plots and feature decisions | Profiles the untouched panel, distinguishes cadence from candidate seasonality and records feature candidates. The pipeline executes it before preprocessing. |
| `preprocess.py` | Verified snapshot, EDA decisions, origin and cutoff → regional training panel and audit | Resolve reporting calendars, eligibility, regional features, missing/correction flags and exposure. Fit any transforms on available fold history. |
| `backtest.py` | Snapshot date bounds → development/test origin keys and label policy | Derive the initial training cutoff and weekly split calendar. Require complete horizon labels for scoring and return visible reasons for excluded keys. |
| `baseline.py` | Prepared fold and model settings → fitted baseline and posterior predictive paths | Fit the hierarchical Poisson model and simulate the entire bridge from the reporting cutoff through both horizons. |
| `wise.py` | Same fold and WISE configuration → challenger paths and ablation results | Planned challenger on the baseline interface, with identical draw and forecast semantics. |
| `evaluate.py` | Paths, forecast keys and matured observations → interval summaries, scores, paired differences and diagnostics | Aggregate pathwise, expose denominators and apply the model-specific acceptance rules. |
| `decision.py` | Posterior totals and cost scenarios → utility by action and selected level | Apply the same action set, cost units and tie rule to both tracks. Preserve sensitivity results. |
| `finalize.py` and `notebooks/regional_release_report.ipynb` | Persisted run tables → model report, regional tables and Comet figures | Render and check the saved results, then record a research-release decision. |
| `pipeline.py` | Resolved run request → versioned local artifact directory and stage status | Orchestrate the same stages in local and hosted runs. Make retries idempotent and record failure reasons before promotion. |
| `prior_checks.py` | Initial training prefix and prior samples → prior predictive table | Check 21-day paths from zero and high historical counts, including extreme and overflow frequencies. |
| `manifest.py` | Registered dataset version → verified local CSV | Validate manifest records and immutable history, then verify or download the bytes. |
| `current.py` | Registered snapshot and issue date → current forecasts or abstentions | Apply the same reporting and cadence rules to the most recent completed Sunday, using all eligible history through its cutoff. |

Keep individual region-day observations, origin-specific predictors and subsequently matured labels as distinct inputs. For example, for a Sunday origin with a seven-day embargo, the predictor panel ends the preceding Sunday. The forecast must simulate the gap before collecting draws for Monday onward. A keyed merge at report time can attach the outcome seen later without changing the forecast record.

See the [output contracts](../../reports/README.md) and [verification cases](../../tests/README.md) before integrating the two model tracks.
