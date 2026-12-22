# CV bullets — Shopee Seller Performance & Fulfillment (synthetic data)

**Project line**

Shopee Seller Performance & Fulfillment — end-to-end analytics engineering project (Python, BigQuery, dbt, Power BI), simulated e-commerce data · github.com/Duong-Thien/shopee-seller-fulfillment-analytics

**Bullets (pick 3)**

- Built an ELT pipeline from 9 raw CSVs (~300k rows) to a BigQuery star schema with dbt (staging → intermediate → marts, tests including reconciliation to source and of every analysis table), and an 8-page Power BI report generated as code (TMDL + PBIR).
- Found that 62% of late deliveries were intra-city orders with a 3-day promise despite the same ~50h transit as inter-city; simulated a 4-day promise cutting the late rate from 10.6% to 6.1%.
- Isolated a regional carrier failure from a weekly trend: one carrier's deliveries to two provinces went from 6–7% to 93% late from 1 April; combined with the SLA change, two actions would avoid 73% of late orders vs 21% for the brief's "10 sellers + 3 routes" approach.
- Ranked sellers with Wilson 95% confidence intervals and a minimum sample, then a before/after split showed 18 sellers whose hand-over time jumped from ~13h to ~58h on 1 April (late rate 5–7% → 46–47%); prioritised the 10 with the most avoidable late orders.
- Defined 14 KPIs with explicit numerators, denominators and censoring rules (overdue backlog counted as late, 30-day repeat only for customers with a full window), documented in a glossary and data quality report.

**If asked in interview**

- Data is simulated for training; findings show method, not real business impact.
- AI-assisted coding was used; KPI definitions, checks against source totals and the recommendations were reviewed and decided by me.
