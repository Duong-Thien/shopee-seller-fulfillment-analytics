"""
10_analysis.py — In tóm tắt kết quả phân tích từ Dan_Shopee_mart.ana_* (CHỈ ĐỌC, không ghi gì lên BigQuery).

Từ 22/12/2026 toàn bộ 15 bảng ana_* là model dbt trong dbt/models/marts/analysis/
(Wilson CI, median/P90, xếp hạng seller/tuyến, phân loại nguyên nhân trễ, kịch bản câu 9 đều làm bằng SQL).
Không còn phép tính nào cần Python, nên script này chỉ để đọc nhanh các con số chính sau `dbt build`.

Chạy:  cd dbt && PYTHONUTF8=1 dbt build      # tạo/làm mới bảng ana_* (và test đối soát)
       python python/10_analysis.py          # in tóm tắt

Data synthetic. Mọi liên hệ là quan sát, không khẳng định nhân quả.
"""
from __future__ import annotations

import pathlib
import sys

import pandas as pd
from google.cloud import bigquery
from google.oauth2 import service_account

BASE = pathlib.Path(__file__).resolve().parents[1]
KEY_PATH = BASE / "key" / "jda-k1-2afad6d8f47e.json"
PROJECT_ID = "jda-k1"
MART = "Dan_Shopee_mart"
assert MART.startswith("Dan_"), "Sai dataset"

QUERIES = {
    "Top sellers (is_selected)": """
        select priority_rank, seller_id, n_delivered, late_rate, late_rate_ci_low, late_rate_ci_high,
               processing_p50_h, n_seller_avoidable, is_slow_processing
        from `{t}.ana_seller_scorecard` where is_selected order by priority_rank""",
    "Top routes": """
        select priority_rank, route, n_delivered, late_rate, n_carrier_avoidable,
               top_avoidable_carrier, n_top_carrier_avoidable, n_sla_only, is_selected
        from `{t}.ana_route_scorecard` order by priority_rank limit 6""",
    "Root cause (late incl. backlog)": "select * from `{t}.ana_late_root_cause` order by sort_order",
    "Q9 scenarios": "select * from `{t}.ana_q9_scenarios` order by scenario, row_order",
}


def main() -> None:
    creds = service_account.Credentials.from_service_account_file(KEY_PATH)
    client = bigquery.Client(credentials=creds, project=PROJECT_ID)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    for title, sql in QUERIES.items():
        df = client.query(sql.format(t=f"{PROJECT_ID}.{MART}")).to_dataframe()
        print(f"\n== {title} ==")
        print(df.to_string(index=False))


if __name__ == "__main__":
    sys.exit(main())
