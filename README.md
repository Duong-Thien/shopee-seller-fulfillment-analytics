# Shopee Seller Performance & Fulfillment — Analytics Engineering project

> ⚠️ **Synthetic simulated data.** All sellers, customers, carriers and numbers are generated for training purposes. Nothing here describes real Shopee operations.

*(Full README — headlines, architecture diagram, dashboard screenshots — is written on day 3.)*

## Pipeline

CSV → `python/01_load_raw.py` (translate values to English, enforce types, load) → BigQuery `Dan_Shopee_raw`
→ **dbt** (`staging` views → `intermediate` → `marts` tables, 130 tests) → `python/10_analysis.py` (`Dan_Shopee_mart.ana_*`) → Power BI (PBIP, Import mode).

## How to rerun

```bash
python python/01_load_raw.py                 # load raw (WRITE_TRUNCATE)
cd dbt
cp profiles.example.yml profiles.yml          # point keyfile to your service account
PYTHONUTF8=1 dbt build                        # models + tests (run from inside dbt/)
PYTHONUTF8=1 dbt build --vars '{dry: true}'   # tests only, every model ephemeral, writes nothing
cd .. && python python/10_analysis.py         # analysis tables ana_*
```

## BigQuery storage & expiration (sandbox)

The class project `jda-k1` runs in **BigQuery sandbox mode (billing disabled)**. Consequences:

| Dataset | Created by | Expiration |
|---|---|---|
| `Dan_Shopee_raw` | load jobs (`01_load_raw.py`) | **None** — checked 2026-12-18: dataset has no default expiration and all 9 tables have `expires = None` |
| `Dan_Shopee_staging` | dbt (views) | Dataset default **60 days** (set 2026-12-18) |
| `Dan_Shopee_mart` | dbt (tables) + analysis (`ana_*`) | Dataset default **60 days** (set 2026-12-18) |

Sandbox blocks `CREATE TABLE/VIEW` unless the dataset has a default expiration ≤ 60 days. Each `dbt build` recreates the objects and resets the 60-day clock; if the Power BI refresh fails with "table not found", rerun `dbt build` and `python/10_analysis.py`.

## Data quality

See [`docs/data_quality_report.md`](docs/data_quality_report.md).
