# Experiment configuration

Create these files when their consumers are implemented. Keep published configurations under version control and attach their effective values and digests to each run. A model comparison uses one shared study design.

| Future file | Contents | Consumer |
| --- | --- | --- |
| `study.yaml` | Snapshot-based cohort and calendar rules, target unit, horizons, reporting embargo, label completeness and cadence eligibility rules. Record the resolved countries, cutoff and origin dates with each run. | Raw EDA, preprocessing and scoring |
| `baseline.yaml` | Baseline track ID, hierarchical Poisson specification, prior scales, sampler settings, seeds and diagnostic thresholds | Baseline model and fit diagnostic report |
| `wise.yaml` | WISE track ID, overdispersion and time-varying terms, candidate seasonal terms, ablation identifiers and comparison gates | WISE fit and paired evaluation |
| `decision.yaml` | Actions, reference action, effectiveness and cost assumptions with units and horizon, sensitivity grid and deterministic tie rule | Shared expected-utility analysis |
| `pipeline.yaml` | Enabled tracks, output destination, Comet project settings and release target | Local runner and trusted GitHub workflows |

The [baseline contract](../docs/baseline.md) and [WISE contract](../docs/wise.md) supply the field meanings and initial values. Validate config before fitting. Reject intersecting development/test target windows, mismatched units, unknown country codes, invalid probabilities and unordered scenario levels as applicable. Comparing models requires the same study and decision configurations.

The current data version and verified object location belong to `dataset/manifest.json`. Supply credentials at runtime. Record the resolved configuration with the output so a later config edit cannot change the interpretation of an old run.
