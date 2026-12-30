# Operating the batch warning system

This is the contract for future GitHub Actions jobs. A new data version enters the system when its manifest change reaches `main`. The continuous training run then produces dated regional forecasts, decision tables and evidence for a release. A maintainer can trace a table cell back to the code, data snapshot, model and forecast origin used to produce it.

## Register a snapshot

Keep the raw bytes in immutable object storage and the small manifest in Git. The existing file at `dataset/07dec20267/compact.csv` is 186,654,095 bytes, about 178 MiB. GitHub blocks regular Git files larger than 100 MiB. A fresh runner must be able to resolve the approved object to those same bytes. [GitHub file size limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)

1. Preserve the provider's original file under a new version in storage. Use an object version or a write-once, content-addressed location. Record its source, actual retrieval time if known, exact size and SHA-256 of the CSV bytes. Overwriting a published version breaks historical runs.
2. In one pull request, append its record to `dataset/manifest.json` and set `active_version` to its ID. The initial record for the local snapshot can be registered once its immutable object exists. Its SHA-256 is `4be546959b228051ef8584eeecd3f913f22fa23a8e61d922ea920e906c876906`. The folder label is an opaque ID.
3. On merge, download the selected version to a temporary file, check its size and hash, then expose it as `dataset/<version>/compact.csv`. A valid local cache hit passes the same checks. Record the verified digest and active Git commit before opening the file for analysis.

| Manifest field | Contract |
| --- | --- |
| `schema_version` | Integer identifying the manifest format. Start at 1. |
| `active_version` | ID of the snapshot selected for automatic training. Resolve by exact match. |
| `snapshots` | Append-only array with one record per version. Preserve previous objects so reruns can retrieve them. |
| `version` | Unique, path-safe directory component. Corrections receive a fresh ID. |
| `uri` | Credential-free immutable HTTPS object location. A private store receives a read-only credential only in the trusted download job. |
| `sha256`, `size_bytes` | Lowercase hex digest of the unmodified CSV and its positive byte length. |
| `source`, `retrieved_at_utc` | Provider attribution with source locator and UTC acquisition timestamp. For inherited data with unknown retrieval time, use null and explain the gap in `acquisition_note`. |
| `supersedes` | Optional ID of the earlier version when a provider revises a snapshot. Preserve both records. |

The first registration, an append with a new active version, and a deliberate replay are distinct events. A new identifier that points to previously trained bytes should link to the prior result when code and configuration also match. A changed digest under an existing ID fails validation. Adding an object outside Git, or changing a local cached file, becomes visible to CI through the manifest update.

## Training and delivery sequence

| Stage | Evidence consumed and produced | On failure |
| --- | --- | --- |
| CI | On pull requests and pushes to `main`, run a clean dependency install, static checks and fixture tests. Check manifest schema and history, raw-schema compatibility, cutoff-safe features, forecast shape, expected utility and bundle loading as those components are implemented. | Publish named failures. A failed required check blocks the dependent training or delivery jobs. |
| Intake and EDA | Resolve the event's commit and active snapshot. Verify bytes, columns and region/date keys. Run raw EDA before preprocessing. Compare cadence, missingness, weekly reporting concentrations, recurrence evidence, revisions and latest usable report by region against the previous snapshot. Save the EDA and eligibility decisions. | Fail intake for corrupt or structurally incompatible input. Tag low-coverage regions with a reason and apply the cohort rules in the model specs. |
| Preprocess and split | Materialize the recorded cohort, as-of boundaries, folds and label masks. Record which dates and regions have evidence at each origin. Pin the dependency lock, config, random seeds and data fingerprint. | Hold the run if chronology, target availability or split checks fail. |
| Train and evaluate | Fit the brief's baseline first and produce its posterior predictive forecasts, utility analysis and regional tables. On WISE-enabled runs, wait for an eligible baseline on the same inputs, then run the paired WISE evaluation. Store scores by region, origin and horizon with denominators, diagnostics and a comparison report. | Preserve scores and reasons, even for a failed quality gate. Follow the numerical gates and fallback decisions in the model specifications. |
| Package | Assemble the exact fitted candidate, required preprocessing state, batch forecast and decision tables, sensitivity analysis, evaluation evidence, model card and provenance. Include digests. Run a clean-load batch smoke test with one known origin. | Withhold promotion until the emitted package passes the smoke test. |
| Deliver | Publish an immutable, uniquely tagged GitHub Release for an eligible batch bundle. Mark a candidate as the current batch release only after its assets and checksums are verified. Record the prior release and comparison outcome. | Keep serving the last successful deployment and retain diagnostic artifacts with the candidate run. |

Baseline-only delivery is the first milestone. WISE is enabled explicitly in tracked configuration after the baseline has an accepted reference run. Score both versions on the same eligible origin/region rows and matured labels. When a released model already exists, compare the candidate and incumbent on common evidence available at the current evaluation cutoff, as permitted by the model specs. Keep an eligible incumbent until the replacement passes the promotion gate. [Baseline specification](baseline.md) · [WISE specification](wise.md)

## Run identity, release and rollback

### Historical study and new issue dates

On every new version, derive the historical calendar from the full snapshot. Compare revisions on shared country, origin and horizon keys and record keys added or removed by a change in coverage. Separately prepare a **new batch issue** on the most recent completed Sunday as of the recorded UTC run time, or at an explicitly selected historical origin for replay. Persist the origin at run creation so a retry keeps the same dates. A historical replay carries its issue date in run metadata.

For each new issue use the same horizon, embargo, cadence and country rules as the accepted model. Use all eligible history in the version through its usable-data cutoff. Record the snapshot bounds, issue cutoff and training rows per series. An advanced origin can have a forecast even while its future truth is pending. When a version revises old observations, save the revised evaluation with its truth vintage.

Before releasing a new issue, check each country's recent reporting calendar through the cutoff. Abstain on stale or ineligible countries and show the reason. If no country qualifies, publish the diagnostic run summary and retain the incumbent with its original issue date. Never re-date a historical study table as a current forecast. Track forward evaluation on newly matured origins separately from the frozen study, especially after earlier final scores have been disclosed.

### Publication and recovery

For the first baseline-only release, apply the evidence floor and integrity checks in the baseline contract. For a WISE challenger, first apply its paired gates against the reference baseline. If the deployed model uses a **different** configuration from that reference, also replay the incumbent's configuration on the candidate's exact evaluation dates, refitting from each origin's available prefix. Using a model fitted through the end of the study would leak later observations into early-origin predictions. A replacement must also cover the incumbent's eligible rows, pass diagnostics and decision checks, and achieve a strictly lower overall WIS with no higher WIS at either horizon against that incumbent. Use the same 80% calibration tolerance as the WISE gate. Ties, failed gates or insufficient matched outcomes retain the incumbent configuration. A new issue using the **same** accepted configuration can refresh its fit and dated outputs after passing the data, fit and packaging checks; it does not need to outperform itself.

- A training record identifies the data hash, Git commit, dependency lock digest, training/evaluation config digest, model variant, forecast origin and fold definition. Record the GitHub run ID and attempt separately. For deduplication, compare *training-relevant* code/configuration and data digests so a change to documentation or a replay of identical bytes can reuse eligible evidence.
- Keep one candidate record per logical run. Store an experiment ID and final artifact digests with it. A retry can resume or link prior completed work. Failed uploads leave the candidate unpublished. Verify all assets on a draft release before publishing.
- Serialize promotions. Immediately before changing the current deployment, recheck the desired data version, current configuration, existing incumbent and candidate state. A historical dispatch may reproduce an earlier release. An older or superseded job finishing late must not move the current deployment. Use one authoritative pointer, such as the last successful deployment in the GitHub `batch-production` environment, referencing an immutable release tag. Consumers use that deployment record.
- To roll back, select the previous accepted tag from the deployment history, verify its checksums and clean-load smoke result, then record a new deployment pointing to it with the reason and time. Preserve forecast vintages, release history and failed-run evidence. The next data version starts the loop again.

## Training visualization in Comet

The local training process reads `COMET_API_KEY` from the ignored repository-root `.env`. Trusted Actions jobs read a separately provisioned Actions secret of the same name. The workspace owner supplies the workspace and project through `COMET_WORKSPACE` and `COMET_PROJECT_NAME`. Load credentials only in the trusted tracking job or step. Restrict logged parameters, environment capture and uploaded files to an explicit allowlist. [Comet SDK configuration](https://www.comet.com/docs/v2/guides/experiment-management/configure-sdk/) · [GitHub Actions secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)

Give each fitted variant an experiment linked to its GitHub run and baseline reference. Tag the snapshot, model version and forecast vintage. Log configuration and seed, sampler diagnostics, interval coverage, eligible counts, 7- and 14-day weighted interval scores and mean absolute errors, utility by intervention cost and elapsed time. Attach regional observed-versus-predicted plots with uncertainty, horizon-level calibration plots and a cost-sensitivity plot. Annotate missing scores with their reason. Store the Comet experiment URL in the run summary and release metadata. [Reporting outputs](../reports/README.md) · [Regional forecast notebook](../notebooks/regional_release_report.ipynb)

Fork pull requests use a tracker stub and fixture data. On a trusted run, detect missing credentials before starting a long fit. For a transient Comet outage, retain local tracking data and reports as private run artifacts, retry sync against the same candidate identity, then resume delivery once required evidence is available.

## Close the feedback loop

For origin O and horizon H, the last target day is O+H. With the pilot's seven-day reporting embargo, consider the label mature no earlier than the end of O+H+7. Score against the earliest registered snapshot with a verified as-of time at or after that boundary and complete valid counts for all H dates. The as-of time can be the observed ingestion time when a new snapshot is registered or a verified historical release time. Record which was used. If an acquisition time is unknown, its retrospective labels can score the historical study, but cannot certify what was observable on an earlier calendar date. Keep partial or unverified labels pending in forward monitoring. When a later vintage revises a matured value, append the new value and score with its own vintage and retain the first-matured score.

At forecast time save the region, issue date, target dates, horizon, quantiles, decision and producing release. At the next registered snapshot, join each prior forecast to the newly available observations under the recorded label convention. Record observation vintage, maturation date, coverage and revisions. Report the number that can be scored, interval coverage, predictive scores and changes in the distribution of alerts. Separate reporting-cadence changes from changes in forecast quality. If labels remain incomplete, retain those forecasts as pending.

Include the dated feedback report in the new run. Deterioration or changing coverage opens an investigation into reporting, preprocessing or model assumptions. Configuration adjustments enter via a reviewed change and a new baseline comparison. Material revisions retain their new snapshot ID so both the originally observed outcome and the revised evaluation can be reconstructed.

## How the supplied lecture applies

The supplied `Tong-Quan-Mlops-Bai.html` sections “DVC — Data Versioning,” “MLflow Tracking • 4 Components,” “Traditional vs ML CI/CD,” and “Monitoring chi tiết” motivate immutable data, linked experiment evidence, distinct data/model tests and feedback from later observations. Here the manifest provides data lineage, Comet holds experiment evidence and GitHub Releases carry the accepted batch products. Evaluation criteria come from the forecast and decision specifications.
