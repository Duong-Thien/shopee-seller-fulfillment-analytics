# How to review this project

> Data is **synthetic** (simulated for training), not real Shopee operations. Period 2026-01-01 to 2026-06-30, snapshot 2026-07-01 00:00 (Asia/Ho_Chi_Minh), VND.

## 1. Open in this order (about 20 minutes)

1. [`README.md`](../README.md): headline findings, architecture, how to rerun.
2. Slides: `docs/Shopee_slides.pdf` (8 slides). Dashboard export: `docs/Shopee_dashboard.pdf`.
3. [`docs/de_cuong.md`](de_cuong.md): users, decisions, the 9 questions with source table, metric and denominator, scope.
4. [`docs/model.md`](model.md): ER diagram, fact/dimension grain, filter paths, role-playing date.
5. [`docs/data_quality_report.md`](data_quality_report.md): QA results on the raw data.
6. [`docs/findings.md`](findings.md): every answer with its numbers (Vietnamese).
7. [`docs/kpi_reconciliation.md`](kpi_reconciliation.md): 6 KPIs DAX vs SQL under the same filters, 5 slicer scenarios.
8. `pbi/Shopee.pbip` in Power BI Desktop: Contents page first, Glossary page for definitions.
9. [`docs/qa_phan_bien.md`](qa_phan_bien.md): what could be wrong with the analysis and how it was checked.
10. [`docs/checklist_status.md`](checklist_status.md): checklist item → evidence.

## 2. Rerun from raw data

Requirements: Python 3.10+, a service account key with access to `jda-k1` (place it in `key/`, never committed), dbt-core 1.12 + dbt-bigquery 1.12, Power BI Desktop.

```bash
python -m venv .venv-dbt && .venv-dbt/Scripts/pip install -r requirements.txt "dbt-core==1.12.*" "dbt-bigquery==1.12.*"
python python/01_load_raw.py --dry-run      # read the 9 CSVs, translate, enforce types, validate; writes nothing
python python/01_load_raw.py                # load Dan_Shopee_raw (WRITE_TRUNCATE, row counts checked)
cd dbt && cp profiles.example.yml profiles.yml   # set keyfile
PYTHONUTF8=1 dbt build                      # staging → marts → 21 ana_* tables + 167 tests
PYTHONUTF8=1 dbt build --vars '{dry: true}' # tests only, writes nothing (sandbox-friendly)
cd .. && python python/10_analysis.py       # optional: print key results (read-only)
python python/20_build_pbi.py               # regenerate Power BI model + report files
```

Then open `pbi/Shopee.pbip`, click **Refresh**, and use BigQuery sign-in with the same account.

Checks that the rerun is correct:
- `dbt build` ends with `ERROR=0`. Tests `recon_*_vs_raw` compare mart totals with raw. `recon_analysis_vs_fct` compares every `ana_*` total with `fct_orders`.
- Dashboard Executive cards: 50,000 orders · 172.49bn VND delivered GMV · 89.4% on-time · 4.7% cancellation · 168.80bn VND net cash · 41.6% 30-day repeat.

Notes: CSVs in `data_raw/` are the original files (Vietnamese without diacritics). BigQuery raw values are translated to English via `mappings/value_mapping.csv`; the loader checks the translation both ways. The class project is a BigQuery sandbox: tables expire after 60 days, so rerun `dbt build` if Power BI cannot find a table.

## 3. Where each question is answered

| # | Question | Dashboard page | SQL (dbt model) | Findings section |
|---|---|---|---|---|
| 1 | Orders, delivered, GMV by month; volume vs value | Executive | `ana_monthly_trend` | Câu 1 |
| 2 | Campaign vs normal days (orders, cancel, subsidy, late) | Campaign & cash, Commercial & customer | `ana_campaign_month`, `ana_campaign_late`, `ana_campaign_promo` | H4 |
| 3 | Sellers with high cancel/late and enough orders | Seller | `ana_seller_scorecard`, `ana_seller_month` | H3 |
| 4 | Seller processing vs carrier transit | Executive (root cause), Fulfillment | `ana_late_root_cause`, `int_late_orders` | Phân rã nguyên nhân |
| 5 | Carrier quality over time and region | Fulfillment | `ana_carrier_weekly`, `ana_carrier_route_month`, `ana_route_scorecard` | H1 |
| 6 | Low reviews vs late, category, seller | Commercial & customer | `ana_rating_by_late`, `ana_rating_confounding` | H5 |
| 7 | GMV → net merchandise → cash → refunds | Campaign & cash | `ana_cash_reconciliation` | Câu 7 |
| 8 | Repeat customers, 30-day window | Executive (card) | `ana_repeat_cohort`, `ana_repeat_contribution` | Câu 8 |
| 9 | 10 sellers + 3 routes: who, why, how to measure | Executive, Action | `ana_q9_scenarios` | Câu 9 |

All dbt models are in `dbt/models/marts/analysis/`; QA queries in `dbt/analyses/qa_*.sql`.
