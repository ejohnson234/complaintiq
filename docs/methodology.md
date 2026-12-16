# Data contract and methods

## Provenance and scope

The intended source is the [CFPB public complaint database](https://www.consumerfinance.gov/data-research/consumer-complaints/) via its [bulk ZIP](https://files.consumerfinance.gov/ccdb/complaints.csv.zip). The [search API documentation](https://cfpb.github.io/api/ccdb/) is a reference only. The environment proxy denied all three hosts with HTTP 403 on December 16, 2026. No live retrieval occurred. Confirm current headers, historical taxonomy, licensing and publication rules against official materials before using real data. Use only permitted public extracts. Do not attempt reidentification.

The fixture uses Python 3.12, seed 42, rising counts and artificial March/September peaks. Its as-of date is December 1, 2026. January 2023 through September 2026 contain 45 complete simulated months. The last generated day is September 28. SHA-256 is `3f07c94ef92d8229f1a5975fd0f20cf57ed33a54c201cc01286750625a15d623`.

Of 19,534 rows, 19,531 were accepted. One invalid row, one duplicate and one mortgage were removed. State is missing on 3,794 accepted rows. All accepted rows have known timely flags. September has 607 complaints, up 93 from August and 76 from the prior September. The prior three months averaged 490.7.

### Processing rules

- Ingestion requires UTF-8 CSV or a ZIP containing one CSV. Required fields are Complaint ID, Date received (ISO), Product, Sub-product, Issue, Company, State and Timely response?. Blank state and company become null. Only Yes and No contribute to known timely responses. Additional fields remain private in the raw file. Never commit data, narratives, ZIP codes or credentials.
- The local data directory stores content-addressed raw bytes. Keep it access-controlled and apply your organization's retention rules. The snapshots table stores JSONB manifests, acquisition start time on this machine, supplied extract date, checksum, scope, fields, taxonomy and transformation versions. The URL for local imports is the expected upstream source, not verified provenance. Validate local files independently.
- The maturity rule keeps full months ending before the month containing the as-of date minus 60 days, capped at December 2026. This conservative heuristic allows publication lag but cannot guarantee completeness or prevent revisions. All companies and states are retained, including missing geography. The US regulator defines the source population. There is no residency screen.
- Taxonomy v1 maps Credit card to Cards and Checking or savings account to Deposits. Credit card or prepaid card requires a sub-product containing “credit card” to avoid conflating prepaid complaints. Ambiguous rows may be undercounted. Issues retain trimmed source labels. Category changes can mimic growth. No historical crosswalk beyond these product rules is asserted.
- Invalid IDs, missing required product or issue values, malformed dates and malformed row widths are rejected before date and product exclusion. First valid in-scope ID wins. Quarantine stores rejected and duplicate CSV record ordinals (one-based, header excluded). Fatal parsing or schema errors abort activation.
- complaints uses a composite snapshot and ID key. A single transaction serializes writers, bulk loads rows, reconciles source dispositions and stored counts, then switches the unique active snapshot. Rerunning the same inputs reactivates that version. No snapshot union or automatic fixture fallback occurs. The overview independently reconciles issue and monthly totals.

## Analysis

Counts are observed submissions. Selection, publication, changes in reporting behavior and unknown customer exposure preclude inference of incidence, actual harm, misconduct, internal workload or service effectiveness. The timely flag is not a resolution duration. Grouped counts can be small. Review disclosure controls before distributing results.

SQL groups by month received. Differences use lags of one and twelve months. The rolling mean excludes the current month and requires three prior observations. These comparisons are descriptive. Missing months cannot be distinguished from true zeros, so incomplete windows suppress comparisons and forecasting. A complete series does not prove that the underlying extract was comprehensive.

### Forecast record for the synthetic fixture

The naive model repeats the last observation. Seasonal naive repeats each corresponding month from one year earlier. Both use fixed rules, no tuning, and horizons 1–3. Validation expands from 24 through 36 training months with 13 overlapping origins. Each model produces 39 errors through March 2026. The last six months are reserved for two sequential forecasts using 39 and 42 training months. The second origin uses observed April–June counts. This is a walk-forward holdout, not a single six-step forecast. Validation errors overlap and are dependent.

| Split | Baseline | MAE | RMSE | Bias | WAPE |
| --- | --- | ---: | ---: | ---: | ---: |
| Validation | Naive | 40.26 | 56.17 | −8.46 | 8.54% |
| Validation | Seasonal naive | 45.69 | 54.16 | −44.77 | 9.69% |
| Holdout | Naive | 68.17 | 77.66 | +4.50 | 13.39% |
| Holdout | Seasonal naive | 50.67 | 53.52 | −50.67 | 9.95% |

Error equals predicted minus observed. Bias averages signed errors. MAE averages absolute errors. RMSE takes the square root of mean squared errors. WAPE divides total absolute error by total actual volume and is undefined for a zero denominator. The API also computes these metrics for each horizon. Future point predictions use all 45 observations after evaluation. October–December predictions are 607 each for naive and 478, 461, 482 for seasonal naive.

The validation MAE favors naive. Seasonal naive has lower holdout MAE but systematically underpredicts this rising fixture. Six errors cannot establish superiority. Retain both benchmarks. A single snapshot cannot recreate historical publication vintages. Do not generalize these results to real complaints.

## Development status

Milestone 1 covers fixture ingestion, local CSV/ZIP parsing, PostgreSQL, five interactive views, two baselines, tests and CI configuration. Live schema compatibility, large-file performance, publication revisions and hosted authentication remain unverified. Full snapshots are retained. Incremental change tracking, an effective-dated taxonomy and a migration history beyond the initial SQL bootstrap remain open. Before production add access controls, small-cell review, bounded retention and query performance checks. The frontend bundles the chart library eagerly.

For Milestone 2, first validate official data and maturity with repeated snapshots. Extend history, compare exposure-aware trends where denominators exist, add residual diagnostics and calibrated prediction intervals, and evaluate advanced models under the same frozen chronological protocol.
