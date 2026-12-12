# Dataset inventory

The bundled snapshot is an OWID-style country panel of reported COVID-19 indicators. Each row describes one location label on one calendar date. The assignment identifies Our World in Data as a source. Record the exact download URL, retrieval time and license when they can be verified. The CSV does not contain those provenance fields. [Project brief](../09_Canh_Bao_Dich_Benh.docx)

## Bundled snapshot

| Property | Value checked from the local file |
| --- | --- |
| Relative path | `dataset/07dec20267/compact.csv` |
| Folder label | `07dec20267` (preserve the literal spelling) |
| Length | 186,654,095 bytes |
| SHA-256 | `4be546959b228051ef8584eeecd3f913f22fa23a8e61d922ea920e906c876906` |
| Shape | 635,097 data rows and 61 columns |
| Coverage | 262 distinct location labels, from 2020-01-01 through 2026-11-08 overall |
| Raw row key | `country` and `date`. Both are populated in every row. There are zero duplicate pairs. |
| Daily target | 617,773 populated `new_cases` cells, of which 417,387 are zero and 200,386 are positive. Another 17,324 cells are missing. All populated values in this file are nonnegative integers. |
| Vietnam | `Vietnam`, code `VNM`. 2,504 calendar rows, 2,500 populated targets and 1,305 explicit zeros. The file contains national observations for Vietnam. |

The row count includes overlapping locations such as `World`, `Asia`, income groups and individual countries. Never sum the full file to estimate global incidence. The bundled baseline panel includes 239 country or territory series with a location code and continent metadata, including Kosovo and Transnistria under their source-specific codes. At ingestion, verify that each selected code maps to one country label.

## Fields used in the project

| Source field | Meaning and coding decision |
| --- | --- |
| `country`, `code`, `continent` | Display label, source location identifier and geographic grouping. Several aggregate rows have codes such as `OWID_WRL`. Some subnational and aggregate labels have blank codes or continents. The code format and continent fields define the cohort in this snapshot. |
| `date` | Calendar date of the supplied observation. Preserve exact dates during joins. No report-publication timestamp or revision history accompanies each row. |
| `new_cases` | Primary outcome in reported cases per day. Preserve blanks, explicit zeros and source corrections as distinct states. A positive weekly batch may be carried on a single date. |
| `total_cases` | Source cumulative count. A within-location difference is a diagnostic for revisions and gaps. Any disagreement with `new_cases` goes in the quality report for review. |
| `population` | Population in people. Check the proposed population exposure for positive values and consistent units before fitting the count model. |
| `new_cases_smoothed`, `new_cases_per_million`, `new_cases_smoothed_per_million` | Published derived measures. Use for descriptive cross-checks. For a lagged model feature, build an explicit trailing window from eligible raw counts so the forecast origin determines which dates enter it. |
| Testing, deaths, hospitalizations, vaccination, policy and demographic columns | Additional indicators with different coverage and timing. For any WISE candidate, document the source column, units, missingness and availability at the forecast origin. |

## Reading the calendar

A populated `new_cases` of zero means the file contains a zero. The underlying reasons can include an uneventful day or a reporting convention. In this snapshot, Vietnam's last positive entry is 2023-10-16. All of its rows in calendar years 2024 and 2025 and the available part of 2026 contain zeros. France's 167 positive entries in the full file all fall on Sundays. These are descriptions of recorded values. Source cadence and collection history are needed to interpret them.

Coverage varies substantially by country and reporting period. Each origin uses the entire available history through its cutoff. The recent cadence and training-history checks determine which series receive daily forecasts. Feature discovery uses the initial training interval, and tuning uses the rolling development origins in the baseline split plan. [Baseline specification](../docs/baseline.md)

## Adding a version

Keep the raw bytes immutable. Associate each version with its exact location, content hash, byte length, source, acquisition time when known, covered dates and schema. Keep the small version descriptor under Git so changing the data version can trigger the project workflow. Preserve old versions so a baseline run can resolve its original inputs. [MLOps specification](../docs/mlops.md)

Start each snapshot with the raw EDA notebook. The full-history analysis compares country and territory reporting curves, annual monthly profiles and seasonal lags across all available dates. It reports how many years and country series support each comparison. The notebook derives the initial training cutoff from the same calendar rule as the baseline. [Raw EDA notebook](../notebooks/01_raw_eda.ipynb)
