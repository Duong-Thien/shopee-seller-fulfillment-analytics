"""
10_analysis.py — Phân tích Ngày 2: đọc mart (Dan_Shopee_mart), tính bảng kết quả, ghi lên Dan_Shopee_mart.ana_*.

Chạy:  python python/10_analysis.py            # tính + ghi BQ (WRITE_TRUNCATE từng bảng ana_*)
       python python/10_analysis.py --dry-run  # chỉ tính và in tóm tắt, không ghi

Nguồn bảng:
  - sql/analysis/ana_*.sql     → mỗi file thành 1 bảng ana_<tên file>
  - sql/analysis/_late_orders.sql → đơn delivered + cờ "trễ có thể tránh" → dùng cho scorecard seller/tuyến
  - sql/analysis/_late_incl_backlog.sql → mọi đơn trễ (gồm overdue backlog) → phân loại nguyên nhân
  - Tính trong Python: ana_seller_scorecard, ana_route_scorecard, ana_late_root_cause(_month), ana_q9_scenarios

Data synthetic. Mọi liên hệ là quan sát, không khẳng định nhân quả.
"""
from __future__ import annotations

import argparse
import math
import pathlib
import sys

import pandas as pd
from google.cloud import bigquery
from google.oauth2 import service_account

BASE = pathlib.Path(__file__).resolve().parents[1]
KEY_PATH = BASE / "key" / "jda-k1-2afad6d8f47e.json"
PROJECT_ID = "jda-k1"
MART = "Dan_Shopee_mart"
SQL_DIR = BASE / "sql" / "analysis"
assert MART.startswith("Dan_"), "Sai dataset - dừng để tránh ghi đè bảng người khác"

MIN_SELLER_DELIVERED = 200   # ngưỡng mẫu tối thiểu để xếp hạng seller
MIN_ROUTE_DELIVERED = 200    # ngưỡng mẫu tối thiểu để xếp hạng tuyến
TOP_SELLERS = 10
TOP_ROUTES = 3
SLOW_SELLER_P50_H = 18       # median xử lý ≥ 18h = nhóm chậm (khoảng trống tự nhiên 14,2h → 19,5h)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Khoảng tin cậy Wilson 95% cho tỷ lệ k/n (ổn định hơn xấp xỉ chuẩn khi n nhỏ hoặc p gần 0/1)."""
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return (center - half, center + half)


def run_sql(client: bigquery.Client, path: pathlib.Path) -> pd.DataFrame:
    return client.query(path.read_text(encoding="utf-8")).to_dataframe()


def seller_scorecard(late: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    """Câu 3, 4, 9: 1 dòng/seller. Xếp hạng theo số đơn trễ seller-avoidable, chỉ seller đủ mẫu."""
    o = orders.groupby("seller_id").agg(
        n_orders=("order_id", "size"),
        n_cancelled=("is_cancelled", "sum"),
    )
    g = late.groupby("seller_id")
    d = pd.DataFrame({
        "n_delivered": g.size(),
        "n_late": g["is_late"].sum(),
        "n_seller_avoidable": g["seller_avoidable"].sum(),
        "n_carrier_avoidable": g["carrier_avoidable"].sum(),
        "processing_p50_h": g["processing_hours"].median(),
        "processing_p90_h": g["processing_hours"].quantile(0.9),
        "transit_p50_h": g["transit_hours"].median(),
        "avg_rating": g["rating"].mean(),
        "n_reviews": g["has_review"].sum(),
    })
    s = o.join(d).reset_index()
    s["cancellation_rate"] = s["n_cancelled"] / s["n_orders"]
    s["late_rate"] = s["n_late"] / s["n_delivered"]
    ci = s.apply(lambda r: wilson(int(r.n_late), int(r.n_delivered)), axis=1)
    s["late_rate_ci_low"] = [c[0] for c in ci]
    s["late_rate_ci_high"] = [c[1] for c in ci]
    overall = late["is_late"].mean()
    s["late_rate_overall"] = overall
    s["is_late_significantly_high"] = s["late_rate_ci_low"] > overall
    s["is_slow_processing"] = s["processing_p50_h"] >= SLOW_SELLER_P50_H
    s["is_eligible"] = s["n_delivered"] >= MIN_SELLER_DELIVERED
    s = s.sort_values(["is_eligible", "n_seller_avoidable", "late_rate"], ascending=[False, False, False])
    s["priority_rank"] = range(1, len(s) + 1)
    s.loc[~s["is_eligible"], "priority_rank"] = pd.NA
    s["is_selected"] = s["is_eligible"] & (s["priority_rank"] <= TOP_SELLERS)
    return s.reset_index(drop=True)


def route_scorecard(late: pd.DataFrame) -> pd.DataFrame:
    """Câu 4, 5, 9: 1 dòng/tuyến origin → delivery. Xếp hạng theo số đơn trễ carrier-avoidable."""
    g = late.groupby(["route", "origin_city", "delivery_city", "route_type"])
    r = pd.DataFrame({
        "n_delivered": g.size(),
        "n_late": g["is_late"].sum(),
        "n_carrier_avoidable": g["carrier_avoidable"].sum(),
        "n_seller_avoidable": g["seller_avoidable"].sum(),
        "n_sla_only": g["sla_only"].sum(),
        "transit_p50_h": g["transit_hours"].median(),
        "transit_p90_h": g["transit_hours"].quantile(0.9),
    }).reset_index()
    # carrier đóng góp nhiều đơn carrier-avoidable nhất trên tuyến
    top_c = (late[late["carrier_avoidable"]]
             .groupby(["route", "carrier"]).size().rename("n").reset_index()
             .sort_values("n", ascending=False).drop_duplicates("route"))
    r = r.merge(top_c.rename(columns={"carrier": "top_avoidable_carrier", "n": "n_top_carrier_avoidable"}),
                on="route", how="left")
    r["late_rate"] = r["n_late"] / r["n_delivered"]
    ci = r.apply(lambda x: wilson(int(x.n_late), int(x.n_delivered)), axis=1)
    r["late_rate_ci_low"] = [c[0] for c in ci]
    r["late_rate_ci_high"] = [c[1] for c in ci]
    r["is_eligible"] = r["n_delivered"] >= MIN_ROUTE_DELIVERED
    r = r.sort_values(["is_eligible", "n_carrier_avoidable", "late_rate"], ascending=[False, False, False])
    r["priority_rank"] = range(1, len(r) + 1)
    r["is_selected"] = r["is_eligible"] & (r["priority_rank"] <= TOP_ROUTES)
    return r.reset_index(drop=True)


ROOT_CAUSES = [  # thứ tự ưu tiên: mỗi đơn trễ vào đúng 1 nhóm đầu tiên nó thỏa
    ("a", "Carrier_B to Binh Duong/Can Tho (from 01/04)"),
    ("b", "Intra-city SLA 3d (on time if SLA = 4d)"),
    ("c", "Slow seller (18) & processing > P90"),
    ("d", "Campaign day"),
    ("e", "Other"),
]


def classify_late(late_all: pd.DataFrame, slow_sellers: set[str]) -> pd.DataFrame:
    """Gán mỗi đơn trễ (gồm overdue backlog) vào đúng 1 nhóm nguyên nhân theo thứ tự ưu tiên a → e."""
    l = late_all.copy()
    a = ((l["carrier"] == "Carrier_B_SIM") & l["delivery_city"].isin(["Binh Duong", "Can Tho"])
         & (pd.to_datetime(l["ordered_date"]) >= "2026-04-01"))
    b = l["is_intra_city"].astype(bool) & ~l["still_late_if_sla_4d"].astype(bool)
    c = l["seller_id"].isin(slow_sellers) & (l["processing_hours"] > l["processing_p90_all_h"])
    d = l["is_campaign"].astype(bool)
    l["root_cause_code"] = "e"
    for code, mask in [("d", d), ("c", c), ("b", b), ("a", a)]:   # gán ngược để nhóm ưu tiên cao ghi đè
        l.loc[mask, "root_cause_code"] = code
    l["root_cause"] = l["root_cause_code"].map(dict(ROOT_CAUSES))
    return l


def late_root_cause(l: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Câu 4 / chart chính trang Executive: số đơn và % theo nhóm; kèm bản theo tháng đặt."""
    # giữ đủ 5 nhóm, kể cả nhóm 0 đơn (để chart hiển thị "Other = 0")
    tot = pd.DataFrame(ROOT_CAUSES, columns=["root_cause_code", "root_cause"])
    tot["n_late_orders"] = tot["root_cause_code"].map(l["root_cause_code"].value_counts()).fillna(0).astype(int)
    tot["pct_of_late"] = tot["n_late_orders"] / tot["n_late_orders"].sum()
    tot["sort_order"] = range(1, len(tot) + 1)
    assert tot["n_late_orders"].sum() == len(l), "Mỗi đơn trễ phải thuộc đúng 1 nhóm"
    by_month = (l.groupby(["ordered_month", "root_cause_code", "root_cause"]).size()
                .rename("n_late_orders").reset_index())
    return tot.reset_index(drop=True), by_month


def write(client: bigquery.Client, name: str, df: pd.DataFrame) -> None:
    table = f"{PROJECT_ID}.{MART}.{name}"
    assert name.startswith("ana_")
    cfg = bigquery.LoadJobConfig(write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)
    client.load_table_from_dataframe(df, table, job_config=cfg).result()
    n = client.get_table(table).num_rows
    assert n == len(df), f"{name}: BQ có {n} dòng, DataFrame có {len(df)}"
    print(f"[write] {table}: {n} rows OK")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    creds = service_account.Credentials.from_service_account_file(KEY_PATH)
    client = bigquery.Client(credentials=creds, project=PROJECT_ID)

    tables: dict[str, pd.DataFrame] = {}
    for path in sorted(SQL_DIR.glob("ana_*.sql")):
        tables[path.stem] = run_sql(client, path)

    late = run_sql(client, SQL_DIR / "_late_orders.sql")
    for c in ["is_late", "seller_avoidable", "carrier_avoidable", "sla_only", "has_review", "is_campaign"]:
        late[c] = late[c].astype(bool)
    orders = client.query(
        f"select order_id, seller_id, is_cancelled from `{PROJECT_ID}.{MART}.fct_orders`").to_dataframe()

    tables["ana_seller_scorecard"] = seller_scorecard(late, orders)
    tables["ana_route_scorecard"] = route_scorecard(late)
    late_all = run_sql(client, SQL_DIR / "_late_incl_backlog.sql")
    slow = set(tables["ana_seller_scorecard"].query("is_slow_processing")["seller_id"])
    assert len(slow) == 18, f"Kỳ vọng 18 seller chậm, ra {len(slow)}"
    classified = classify_late(late_all, slow)
    tables["ana_late_root_cause"], tables["ana_late_root_cause_month"] = late_root_cause(classified)

    # Câu 9: tổng đơn trễ tránh được, đếm theo nhóm nguyên nhân (loại trừ nhau → cộng không trùng)
    sel_sellers = set(tables["ana_seller_scorecard"].query("is_selected")["seller_id"])
    sel_routes = set(tables["ana_route_scorecard"].query("is_selected")["route"])
    cnt = lambda m: int(m.sum())
    A = "A. 10 sellers + 3 routes"
    B = "B. Carrier_B off BD/CT + intra-city SLA 4 days"
    q9 = pd.DataFrame([
        {"scenario": A, "component": "10 sellers (group c)",
         "n_late_avoidable": cnt(classified["seller_id"].isin(sel_sellers) & (classified["root_cause_code"] == "c"))},
        {"scenario": A, "component": "3 routes (group a)",
         "n_late_avoidable": cnt(classified["route"].isin(sel_routes) & (classified["root_cause_code"] == "a"))},
        {"scenario": B, "component": "Carrier_B BD/CT (group a)",
         "n_late_avoidable": cnt(classified["root_cause_code"] == "a")},
        {"scenario": B, "component": "Intra-city SLA 4d (group b)",
         "n_late_avoidable": cnt(classified["root_cause_code"] == "b")},
    ])
    # dòng tổng riêng cho từng kịch bản (không cộng chéo 2 kịch bản)
    tot = q9.groupby("scenario", as_index=False)["n_late_avoidable"].sum()
    tot["component"] = "= Total"
    q9 = pd.concat([q9, tot], ignore_index=True)
    q9["row_order"] = q9.groupby("scenario").cumcount() + 1
    q9["n_late_total"] = len(classified)
    q9["pct_of_late"] = q9["n_late_avoidable"] / len(classified)
    tables["ana_q9_scenarios"] = q9

    # ---- tóm tắt ra màn hình ----
    pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
    s = tables["ana_seller_scorecard"]
    print("\n== Top sellers ==")
    print(s[s.is_selected][["priority_rank", "seller_id", "n_delivered", "late_rate", "late_rate_ci_low",
                            "late_rate_ci_high", "processing_p50_h", "n_seller_avoidable", "is_slow_processing"]]
          .to_string(index=False))
    r = tables["ana_route_scorecard"]
    print("\n== Top routes ==")
    print(r.head(6)[["priority_rank", "route", "n_delivered", "late_rate", "n_carrier_avoidable",
                     "top_avoidable_carrier", "n_top_carrier_avoidable", "n_sla_only"]].to_string(index=False))
    print("\n== Root cause (late incl. backlog) ==")
    print(tables["ana_late_root_cause"].to_string(index=False))
    print("\n== Q9 scenarios ==")
    print(tables["ana_q9_scenarios"].to_string(index=False))

    if args.dry_run:
        print("\n--dry-run: không ghi BigQuery"); return
    for name, df in tables.items():
        write(client, name, df)


if __name__ == "__main__":
    sys.exit(main())
