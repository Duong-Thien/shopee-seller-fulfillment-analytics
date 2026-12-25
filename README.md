# Shopee Seller Performance & Fulfillment — Analytics Engineering project

[![CI](https://github.com/Duong-Thien/shopee-seller-fulfillment-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/Duong-Thien/shopee-seller-fulfillment-analytics/actions/workflows/ci.yml)

**[dbt docs & lineage](https://duong-thien.github.io/shopee-seller-fulfillment-analytics/)** (models, columns, tests, lineage graph) · **[Slides (PDF)](docs/Shopee_slides.pdf)** · **[Dashboard (PDF)](docs/Shopee_dashboard.pdf)**

> ⚠️ **Synthetic simulated data.** All sellers, customers, carriers and numbers are generated for training purposes. Nothing here describes real Shopee operations.

**Stack:** Python · BigQuery · dbt (167 tests) · Power BI (PBIP, generated from code) · Git

**Business question:** which sellers, carriers and routes degrade delivery service, and what do shopping events do to orders, delivery and cash? Users: Head of Operations, Seller Management, Commercial.

![Executive overview](docs/img/02_executive.jpg)

## Headlines (H1 2026, synthetic data)

> **Two changes would avoid 73% of late orders** (3,658 of 5,041): move Carrier_B off routes to Binh Duong/Can Tho, and set the intra-city delivery promise to 4 days. The intra-city SLA change alone takes the late rate from **10.6% to 6.1%**.

Late = delivered after `promised_at`; overall late rate **10.6%** (4,985 / 46,918 delivered orders). Details: [`docs/findings.md`](docs/findings.md).

1. **Intra-city SLA:** 62% of late orders are intra-city, while intra- and inter-city transit are the same (median ~50h). The intra-city promise is 3 days vs 5 for inter-city. In simulation, moving the intra-city SLA to 4 days would remove 2,123 late orders (late rate 10.6% → 6.1%). Trade-off: a longer promise may lower conversion, which this data cannot measure.
2. **Carrier_B broke on 1 April:** orders to Binh Duong and Can Tho went from 6–7% late to **93%** late (median transit 49h → 145h). Other carriers on the same routes stayed around 10%.
3. **18 sellers slowed down on 1 April:** their median hand-over time went from ~13h (same as everyone else) to ~58h, and their late rate from 5–7% to 46–47%. Over the period they are 11% of delivered orders, 26% late vs 8.7%, and the only sellers whose Wilson 95% CI is above the overall rate.
4. **Campaign days** bring 2.9× more orders per day and 2.6× more late deliveries within the same month, carrier and route type, because transit adds about 24h. Seller processing does not slow down.
5. **Late deliveries rate 2.9★ vs 4.4★** (1–2★ share 27.5% vs 0.15%). This is an observed association, not causal.

**Prioritisation (10 sellers + 3 routes):** the 10 sellers and 3 routes ranked by avoidable late orders avoid 1,065 late orders (21%). The two changes above avoid 3,658 (73%); doing the 10 sellers as well brings the total to 4,236 (84%), with no double counting.

**Reviewing this project?** Start with [`docs/HOW_TO_REVIEW.md`](docs/HOW_TO_REVIEW.md).

**Language:** this README, the dashboard, the slides and the dbt docs are in English. The detailed write-ups in `docs/` (findings, data quality, model, KPI reconciliation) are in Vietnamese, the language of the course.

## Architecture

```mermaid
flowchart LR
    A[9 CSV files<br/>~300k rows] -->|python/01_load_raw.py<br/>map labels, type, validate| B[(BigQuery<br/>Dan_Shopee_raw)]
    B -->|dbt staging<br/>views| C[(Dan_Shopee_staging)]
    C -->|dbt intermediate + marts<br/>dims, facts| D[(Dan_Shopee_mart)]
    D -->|dbt marts/analysis<br/>root cause, scenarios, Wilson CI| E[ana_* tables]
    D --> F[Power BI<br/>Import, 8 pages]
    E --> F
    G[python/20_build_pbi.py] -->|writes TMDL + PBIR| F
```

Model ([`docs/model.md`](docs/model.md): ER diagram, dim/fact classification, filter paths): star schema, one-directional filters. `fct_orders` is one row per seller sub-order (order_360: payments, shipment and review aggregated to the order before joining, so no fan-out). `dim_date` is active on order date, inactive on delivery and payment dates.

## Dashboard

**PDF:** [dashboard, 8 pages](docs/Shopee_dashboard.pdf) · [slides, 8 pages](docs/Shopee_slides.pdf)

| | |
|---|---|
| ![Contents](docs/img/01_contents.jpg) | ![Executive overview](docs/img/02_executive.jpg) |
| ![Fulfillment](docs/img/03_fulfillment.jpg) | ![Seller](docs/img/04_seller.jpg) |
| ![Campaign & cash](docs/img/05_campaign_cash.jpg) | ![Commercial & customer](docs/img/06_commercial.jpg) |
| ![Action](docs/img/07_action.jpg) | ![Glossary](docs/img/08_glossary.jpg) |

8 pages: Contents · Executive overview · Fulfillment (month and carrier slicers) · Seller · Campaign & cash · Commercial & customer · Action · Glossary.
Every visual title is a conclusion with its number. A Glossary page defines numerator, denominator and scope for each metric.
KPIs are reconciled DAX vs SQL under the same filters in [`docs/kpi_reconciliation.md`](docs/kpi_reconciliation.md).

## Pipeline

CSV → `python/01_load_raw.py` (map Vietnamese source labels to English through `mappings/value_mapping.csv`, checked in both directions; enforce types; load) → BigQuery `Dan_Shopee_raw`
→ **dbt** (`staging` views → `intermediate` → `marts` tables → `marts/analysis`: 21 `ana_*` tables; 167 tests incl. reconciliation of every `ana_*` total against `fct_orders`) → Power BI (PBIP, Import mode).

All analysis logic is SQL in dbt: Wilson 95% CI (`macros/wilson.sql`), exact median/P90 (`percentile_cont`), minimum-sample ranking of sellers and routes, mutually exclusive root-cause groups and the Q9 scenarios. Thresholds are dbt vars in `dbt_project.yml`. `python/10_analysis.py` only prints a read-only summary.

## Repository

```
python/   01_load_raw.py · 10_analysis.py (read-only summary) · 20_build_pbi.py (Power BI model + report as code)
dbt/      staging · intermediate · marts · marts/analysis (ana_*), sources and tests
pbi/      Shopee.pbip (open in Power BI Desktop) · theme/
ci/       placeholder dbt profile for CI (no credentials)
mappings/ value_mapping.csv (Vietnamese source label → English)
docs/     findings · data quality · model · KPI reconciliation · review guide · PDFs · images
```

## How to rerun

> The 9 source CSVs (`data_raw/`) are course material and are **not included** in this repo. To rerun from scratch, place them in `data_raw/` first. Without them, everything from `dbt/` onward can still be read, linted and parsed (see CI), and the results are in `docs/` and the PDFs.

```bash
python python/01_load_raw.py                 # load raw (WRITE_TRUNCATE)
cd dbt
cp profiles.example.yml profiles.yml          # point keyfile to your service account
PYTHONUTF8=1 dbt build                        # models + ana_* tables + tests (run from inside dbt/)
PYTHONUTF8=1 dbt build --vars '{dry: true}'   # tests only, every model ephemeral, writes nothing
cd .. && python python/10_analysis.py         # optional: print key results (read-only)
python python/20_build_pbi.py                 # model + report files; then open pbi/Shopee.pbip and Refresh
```

## CI

`.github/workflows/ci.yml` runs on every push and pull request, without credentials: `sqlfluff lint dbt/models` (BigQuery dialect, jinja templater, config in `dbt/.sqlfluff`) and `dbt parse` with the placeholder profile. `dbt build` needs BigQuery and is run locally (last run: 210/210 pass). Rules that would change results or schema when "fixed" (column order, `USING` → `ON`, keyword column names) are disabled in `dbt/.sqlfluff` with the reason.

## dbt docs (GitHub Pages)

`.github/workflows/dbt-docs.yml` publishes the dbt docs site on every push to `main` without connecting to BigQuery: `dbt parse` + `dbt docs generate --no-compile --empty-catalog` with a placeholder profile (`ci/profiles.yml`, no credentials), then the column catalog committed at `docs/dbt/catalog.json` is copied in. After changing model columns, refresh the catalog on a machine with BigQuery access:

```bash
cd dbt && PYTHONUTF8=1 dbt docs generate --no-compile && cp target/catalog.json ../docs/dbt/catalog.json
```

## BigQuery storage & expiration (sandbox)

The class project `jda-k1` runs in **BigQuery sandbox mode (billing disabled)**. Consequences:

| Dataset | Created by | Expiration |
|---|---|---|
| `Dan_Shopee_raw` | load jobs (`01_load_raw.py`) | **None** — checked 2026-12-18: dataset has no default expiration and all 9 tables have `expires = None` |
| `Dan_Shopee_staging` | dbt (views) | Dataset default **60 days** (set 2026-12-18) |
| `Dan_Shopee_mart` | dbt (tables, incl. `ana_*`) | Dataset default **60 days** (set 2026-12-18) |

Sandbox blocks `CREATE TABLE/VIEW` unless the dataset has a default expiration ≤ 60 days. Each `dbt build` recreates the objects and resets the 60-day clock; if the Power BI refresh fails with "table not found", rerun `dbt build`.

## Data quality

See [`docs/data_quality_report.md`](docs/data_quality_report.md).

## Limitations

- **Synthetic data.** Every late order is assigned to one root-cause group by priority (Carrier_B → BD/CT, intra-city SLA, slow seller with processing > P90, campaign day, other). In this dataset the residual group "other" is **0**, because the simulator generated late deliveries from exactly these mechanisms. Real data would always leave a residual, and the priority order would change the split.
- **Correlation ≠ causation**: rating vs late delivery is an observed association; other drivers overlap (intra-city, campaign days, Carrier_B, slow sellers).
- **SLA trade-off not measurable**: there is no funnel or conversion data, so the cost of a longer delivery promise is unknown.
- **No commission, inventory, acquisition cost or seller settlement data**: GMV and net captured cash are not platform revenue or profit.
- **End-of-period cohorts are immature**: 713 orders still open at snapshot; 30-day repeat excludes customers with less than 30 days of observation.
