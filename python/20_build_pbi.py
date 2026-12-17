"""
20_build_pbi.py — Sinh/chỉnh Power BI project (PBIP: TMDL + PBIR) bằng code. Chạy lại được nhiều lần.

Điều kiện: pbi/Shopee.pbip đã được tạo bằng Power BI Desktop (Import mode, 24 bảng Dan_Shopee_mart).

Script làm:
  Semantic model (pbi/Shopee.SemanticModel/definition)
    1. Tắt Auto date/time; xóa LocalDateTable_* / DateTableTemplate_* và mọi variation trỏ tới chúng.
    2. Viết lại relationships.tmdl: star một chiều dim → fact. dim_date active với ordered_date,
       inactive với delivered_date / payment_date (dùng USERELATIONSHIP trong measure). ana_* không nối.
    3. Đánh dấu dim_date là date table (dataCategory: Time, date_day isKey).
    4. Bảng _Measures (14 KPI của brief + measure phân tích, có display folder + format string).
    5. Bảng Glossary (DATATABLE) cho trang Glossary; cột tính "Day Type"/"Seller Group" cho nhãn dễ đọc.
    6. Format string cho cột ana_* (rate → %, vnd → #,0, giờ → 0.0).
  Report (pbi/Shopee.Report/definition) — xóa trang cũ, sinh 6 trang:
    Contents · Executive overview · Fulfillment · Seller · Campaign & cash · Glossary
    Mọi trang có footer "Synthetic simulated data" và nút về Contents.

Chạy: python python/20_build_pbi.py
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import uuid

BASE = pathlib.Path(__file__).resolve().parents[1]
SM = BASE / "pbi" / "Shopee.SemanticModel"
DEF = SM / "definition"
TABLES = DEF / "tables"
RPT = BASE / "pbi" / "Shopee.Report" / "definition"

NS = uuid.UUID("6f1c2d5e-9a7b-4c3d-8e2f-0a1b2c3d4e5f")


def tag(*parts: str) -> str:
    """lineageTag ổn định giữa các lần chạy."""
    return str(uuid.uuid5(NS, "|".join(parts)))


# =====================================================================================
# 1. Semantic model
# =====================================================================================
AUTO_DATE = re.compile(r"^(LocalDateTable_|DateTableTemplate_)")


def clean_auto_date() -> None:
    removed = 0
    for f in TABLES.glob("*.tmdl"):
        if AUTO_DATE.match(f.stem):
            f.unlink(); removed += 1
    # variation blocks trỏ tới LocalDateTable
    pat = re.compile(r"\t\tvariation Variation\n(?:\t\t\t.*\n)+\n?")
    for f in TABLES.glob("*.tmdl"):
        s = f.read_text(encoding="utf-8")
        s2 = pat.sub("", s)
        if s2 != s:
            f.write_text(s2, encoding="utf-8")
    m = (DEF / "model.tmdl").read_text(encoding="utf-8")
    m = "\n".join(l for l in m.split("\n")
                  if not re.match(r"ref table (LocalDateTable_|DateTableTemplate_)", l))
    m = m.replace("annotation __PBI_TimeIntelligenceEnabled = 1", "annotation __PBI_TimeIntelligenceEnabled = 0")
    for t in ["_Measures", "Glossary"]:
        if f"ref table {t}\n" not in m:
            m = m.replace("\nref cultureInfo", f"ref table {t}\n\nref cultureInfo", 1)
    (DEF / "model.tmdl").write_text(m, encoding="utf-8")
    print(f"[model] auto date/time off; removed {removed} auto date tables")


RELATIONSHIPS = [
    # (from fact column, to dim column, active)
    ("fct_orders.customer_id", "dim_customer.customer_id", True),
    ("fct_orders.seller_id", "dim_seller.seller_id", True),
    ("fct_orders.campaign_id", "dim_campaign.campaign_id", True),
    ("fct_orders.carrier", "dim_carrier.carrier", True),
    ("fct_orders.ordered_date", "dim_date.date_day", True),
    ("fct_orders.delivered_date", "dim_date.date_day", False),
    # items: seller lấy từ đơn → chỉ 1 đường lọc seller→items (không nối dim_product→dim_seller)
    ("fct_order_items.product_id", "dim_product.product_id", True),
    ("fct_order_items.seller_id", "dim_seller.seller_id", True),
    ("fct_order_items.ordered_date", "dim_date.date_day", True),
    ("fct_payments.seller_id", "dim_seller.seller_id", True),
    ("fct_payments.customer_id", "dim_customer.customer_id", True),
    ("fct_payments.payment_date", "dim_date.date_day", False),
]


def write_relationships() -> None:
    out = []
    for frm, to, active in RELATIONSHIPS:
        out.append(f"relationship {tag('rel', frm, to)}")
        if not active:
            out.append("\tisActive: false")
        out.append(f"\tfromColumn: {frm}")
        out.append(f"\ttoColumn: {to}")
        out.append("")
    (DEF / "relationships.tmdl").write_text("\n".join(out), encoding="utf-8")
    print(f"[model] relationships.tmdl: {len(RELATIONSHIPS)} relationships "
          f"({sum(not a for *_, a in RELATIONSHIPS)} inactive)")


def column_blocks(s: str) -> list[tuple[int, int, str]]:
    """(start, end, name) cho từng block 'column' trong một file table TMDL."""
    starts = [(m.start(), m.group(1)) for m in re.finditer(r"^\tcolumn ('?[^\n=']+'?)", s, re.M)]
    ends = [m.start() for m in re.finditer(r"^\t(column|partition|measure|hierarchy) ", s, re.M)] + [len(s)]
    res = []
    for st, name in starts:
        en = min(e for e in ends if e > st)
        res.append((st, en, name.strip("'").strip()))
    return res


def set_column_prop(table: str, column: str, line: str, replace_prefix: str | None = None) -> None:
    f = TABLES / f"{table}.tmdl"
    s = f.read_text(encoding="utf-8")
    for st, en, name in column_blocks(s):
        if name != column:
            continue
        block = s[st:en]
        if replace_prefix:
            block = re.sub(rf"^\t\t{re.escape(replace_prefix)}.*\n", "", block, flags=re.M)
        if f"\t\t{line}\n" not in block:
            block = re.sub(r"(^\t\tdataType: .*\n)", rf"\1\t\t{line}\n", block, count=1, flags=re.M)
        s = s[:st] + block + s[en:]
        f.write_text(s, encoding="utf-8")
        return
    raise KeyError(f"{table}.{column} không có trong TMDL")


def mark_date_table() -> None:
    f = TABLES / "dim_date.tmdl"
    s = f.read_text(encoding="utf-8")
    if "\tdataCategory: Time\n" not in s:
        s = s.replace("table dim_date\n", "table dim_date\n\tdataCategory: Time\n", 1)
        f.write_text(s, encoding="utf-8")
    set_column_prop("dim_date", "date_day", "isKey")
    set_column_prop("dim_date", "month_label", "sortByColumn: month_num", "sortByColumn")
    set_column_prop("ana_late_root_cause", "root_cause", "sortByColumn: sort_order", "sortByColumn")
    print("[model] dim_date marked as date table")


def format_ana_columns() -> None:
    n = 0
    for f in TABLES.glob("ana_*.tmdl"):
        table = f.stem
        s = f.read_text(encoding="utf-8")
        for _, _, col in column_blocks(s):
            fmt = None
            if re.search(r"(rate|share|pct_|_ci_low|_ci_high)", col):
                fmt = "0.0%"
            elif col.endswith("_vnd") or col.startswith("n_") or col in ("orders_placed", "delivered_orders"):
                fmt = "#,0"
            elif col.endswith("_h") or col.startswith("avg_") or col == "orders_per_day":
                fmt = "0.0"
            if fmt:
                set_column_prop(table, col, f"formatString: {fmt}", "formatString")
                n += 1
    print(f"[model] format strings set on {n} ana_* columns")


def add_calc_column(table: str, name: str, expr: str) -> None:
    f = TABLES / f"{table}.tmdl"
    s = f.read_text(encoding="utf-8")
    if f"\tcolumn '{name}'" in s:
        return
    block = (f"\tcolumn '{name}' = {expr}\n\t\tdataType: string\n\t\tlineageTag: {tag(table, name)}\n"
             f"\t\tsummarizeBy: none\n\n\t\tannotation SummarizationSetBy = Automatic\n\n")
    s = s.replace("\tpartition ", block + "\tpartition ", 1)
    f.write_text(s, encoding="utf-8")


# ---- measures --------------------------------------------------------------------------
F_VOL, F_FUL, F_CUS, F_CASH, F_ANA = ("1. Volume & Value", "2. Fulfillment", "3. Customer",
                                      "4. Cash", "5. Analysis")
DELIV_DATE = "USERELATIONSHIP ( fct_orders[delivered_date], dim_date[date_day] )"
PAY_DATE = "USERELATIONSHIP ( fct_payments[payment_date], dim_date[date_day] )"

MEASURES = [
    # name, DAX, format, folder, description
    ("Orders Placed", "COUNTROWS ( fct_orders )", "#,0", F_VOL,
     "KPI. COUNT order_id, all statuses, by order date."),
    ("Delivered Orders", "CALCULATE ( COUNTROWS ( fct_orders ), fct_orders[is_delivered] = TRUE () )", "#,0", F_VOL,
     "KPI. Orders with status delivered, by order date (order cohort)."),
    ("Delivered GMV", "CALCULATE ( SUM ( fct_orders[gross_merchandise_vnd] ), fct_orders[is_delivered] = TRUE () )",
     "#,0", F_VOL, "KPI. Gross merchandise before discount on delivered orders. Not platform revenue."),
    ("Net Merchandise", "CALCULATE ( SUM ( fct_orders[net_merchandise_vnd] ), fct_orders[is_delivered] = TRUE () )",
     "#,0", F_VOL, "KPI. Gross - item discount on delivered orders. Refunds not deducted."),
    ("Delivered AOV", "DIVIDE ( [Net Merchandise], [Delivered Orders] )", "#,0", F_VOL,
     "KPI. Net merchandise / delivered orders. BLANK when no delivered order."),
    ("Cancelled Orders", "CALCULATE ( COUNTROWS ( fct_orders ), fct_orders[is_cancelled] = TRUE () )", "#,0", F_VOL,
     "Orders with status cancelled, by order date."),
    ("Cancellation Rate", "DIVIDE ( [Cancelled Orders], [Orders Placed] )", "0.0%", F_VOL,
     "KPI. Cancelled / orders placed, order cohort. Latest month not yet stable."),
    ("Delivered Orders (by delivery date)", f"CALCULATE ( [Delivered Orders], {DELIV_DATE} )", "#,0", F_FUL,
     "Delivered orders counted on delivery date (denominator of on-time rate)."),
    ("On-time Deliveries",
     f"CALCULATE ( COUNTROWS ( fct_orders ), fct_orders[is_on_time] = TRUE (), {DELIV_DATE} )", "#,0", F_FUL,
     "Delivered with delivered_at <= promised_at, by delivery date."),
    ("On-time Delivery Rate", "DIVIDE ( [On-time Deliveries], [Delivered Orders (by delivery date)] )", "0.0%", F_FUL,
     "KPI. On-time / delivered, by delivery date. In-transit orders excluded."),
    ("Late Delivery Rate", "IF ( [Delivered Orders (by delivery date)] > 0, 1 - [On-time Delivery Rate] )", "0.0%",
     F_FUL, "1 - on-time delivery rate, by delivery date."),
    ("Overdue Backlog", "CALCULATE ( COUNTROWS ( fct_orders ), fct_orders[is_overdue_backlog] = TRUE () )", "#,0",
     F_FUL, "KPI. In-transit shipments with promised_at before snapshot 2026-07-01 00:00."),
    ("Late Orders (order cohort)",
     "CALCULATE ( COUNTROWS ( fct_orders ), fct_orders[is_late_incl_backlog] = TRUE () )", "#,0", F_FUL,
     "Delivered late + overdue backlog, by order date."),
    ("Late Rate (order cohort)", "DIVIDE ( [Late Orders (order cohort)], [Delivered Orders] + [Overdue Backlog] )",
     "0.0%", F_FUL, "Late incl. overdue backlog / (delivered + overdue backlog), by order date. For trends by order week/month."),
    ("Processing P50 (h)", "MEDIAN ( fct_orders[processing_hours] )", "0.0", F_FUL,
     "KPI. Median of handed_over_at - confirmed_at, handed-over shipments."),
    ("Processing P90 (h)",
     "PERCENTILEX.INC ( FILTER ( fct_orders, NOT ISBLANK ( fct_orders[processing_hours] ) ), fct_orders[processing_hours], 0.9 )",
     "0.0", F_FUL, "KPI. P90 of seller processing hours."),
    ("Transit P50 (h)", "MEDIAN ( fct_orders[transit_hours] )", "0.0", F_FUL,
     "KPI. Median of delivered_at - handed_over_at, delivered shipments."),
    ("Transit P90 (h)",
     "PERCENTILEX.INC ( FILTER ( fct_orders, NOT ISBLANK ( fct_orders[transit_hours] ) ), fct_orders[transit_hours], 0.9 )",
     "0.0", F_FUL, "KPI. P90 of transit hours."),
    ("Average Review", "AVERAGE ( fct_orders[rating] )", "0.00", F_CUS,
     "KPI. Average rating of orders with a review. Missing review is not 0."),
    ("Review Count", "COUNT ( fct_orders[rating] )", "#,0", F_CUS, "Number of reviews (respondents)."),
    ("Low Rating Share",
     "DIVIDE ( CALCULATE ( COUNTROWS ( fct_orders ), fct_orders[has_review] = TRUE (), fct_orders[rating] <= 2 ), [Review Count] )",
     "0.0%", F_CUS, "Share of 1-2 star reviews among orders with a review."),
    ("Repeat Eligible Customers",
     f"CALCULATE ( COUNTROWS ( fct_orders ), fct_orders[is_repeat_eligible_30d] = TRUE (), {DELIV_DATE} )", "#,0",
     F_CUS, "Customers whose first delivery + 30 days <= snapshot, by first delivery date."),
    ("Repeat Customers 30d",
     f"CALCULATE ( COUNTROWS ( fct_orders ), fct_orders[is_repeat_30d] = TRUE (), {DELIV_DATE} )", "#,0", F_CUS,
     "Eligible customers with another non-cancelled order placed within 30 days after first delivery."),
    ("30-day Repeat Rate", "DIVIDE ( [Repeat Customers 30d], [Repeat Eligible Customers] )", "0.0%", F_CUS,
     "KPI. Repeat customers 30d / eligible customers (first-delivery cohort, censored at snapshot)."),
    ("Charge Success",
     f"CALCULATE ( SUM ( fct_payments[amount_vnd] ), fct_payments[payment_type] = \"charge\", fct_payments[payment_status] = \"success\", {PAY_DATE} )",
     "#,0", F_CASH, "Successful charges, by payment date."),
    ("Refund Success",
     f"CALCULATE ( SUM ( fct_payments[amount_vnd] ), fct_payments[payment_type] = \"refund\", fct_payments[payment_status] = \"success\", {PAY_DATE} )",
     "#,0", F_CASH, "Successful refunds, by payment date."),
    ("Net Captured Cash", f"CALCULATE ( SUM ( fct_payments[signed_amount_vnd] ), {PAY_DATE} )", "#,0", F_CASH,
     "KPI. Charge success - refund success, by payment date. Failed/pending excluded. Not profit."),
    ("Shipping Funding Gap", "SUM ( fct_orders[shipping_funding_gap_vnd] )", "#,0", F_CASH,
     "KPI. Shipping cost - (shipping fee - subsidy) on handed-over shipments. Not company profit."),
    # ---- analysis tables
    ("Late Orders (root cause)", "SUM ( ana_late_root_cause[n_late_orders] )", "#,0", F_ANA,
     "Late orders incl. overdue backlog, each assigned to exactly one root cause."),
    ("Share of Late Orders",
     "DIVIDE ( [Late Orders (root cause)], CALCULATE ( [Late Orders (root cause)], ALL ( ana_late_root_cause ) ) )",
     "0.0%", F_ANA, "Root-cause share of all late orders."),
    ("Weekly Late Rate", "DIVIDE ( SUM ( ana_carrier_weekly[n_late] ), SUM ( ana_carrier_weekly[n_resolved] ) )",
     "0.0%", F_ANA, "Late incl. backlog / resolved, by order week (ana_carrier_weekly)."),
    ("Route Late Rate",
     "DIVIDE ( SUM ( ana_carrier_route_month[n_late] ), SUM ( ana_carrier_route_month[n_resolved] ) )", "0.0%",
     F_ANA, "Late incl. backlog / resolved per origin x destination (ana_carrier_route_month)."),
    ("Campaign Orders per Day",
     "DIVIDE ( SUM ( ana_campaign_month[n_orders] ), SUM ( ana_campaign_month[n_days] ) )", "#,0", F_ANA,
     "Orders per day, campaign vs normal days."),
    ("Campaign Cancellation Rate",
     "DIVIDE ( SUM ( ana_campaign_month[n_cancelled] ), SUM ( ana_campaign_month[n_orders] ) )", "0.0%", F_ANA,
     "Cancelled / orders, campaign vs normal days."),
    ("Campaign Late Rate",
     "DIVIDE ( SUM ( ana_campaign_late[n_late] ), SUM ( ana_campaign_late[n_delivered] ) )", "0.0%", F_ANA,
     "Late / delivered, campaign vs normal days, excl. Carrier_B to BD/CT from 01/04."),
]


def write_measures_table() -> None:
    lines = ["table _Measures", f"\tlineageTag: {tag('table', '_Measures')}", ""]
    for name, dax, fmt, folder, desc in MEASURES:
        lines += [f"\t/// {desc}", f"\tmeasure '{name}' = {dax}", f"\t\tformatString: {fmt}",
                  f"\t\tdisplayFolder: {folder}", f"\t\tlineageTag: {tag('measure', name)}", ""]
    lines += ["\tcolumn _", "\t\tdataType: int64", "\t\tisHidden", "\t\tformatString: 0",
              f"\t\tlineageTag: {tag('_Measures', 'col')}", "\t\tsummarizeBy: none", "\t\tisNameInferred",
              "\t\tsourceColumn: [_]", "", "\t\tannotation SummarizationSetBy = Automatic", "",
              "\tpartition _Measures = calculated", "\t\tmode: import", "\t\tsource = ROW ( \"_\", 0 )", "",
              "\tannotation PBI_Id = 0", ""]
    (TABLES / "_Measures.tmdl").write_text("\n".join(lines), encoding="utf-8")
    print(f"[model] _Measures: {len(MEASURES)} measures")


GLOSSARY = [
    # Area, Metric, Definition, Scope / filter
    ("Volume & value", "Orders Placed", "COUNT DISTINCT order_id (one row per seller sub-order in fct_orders).", "All statuses; by order date."),
    ("Volume & value", "Delivered Orders", "Orders with order_status = delivered.", "Order cohort (order date)."),
    ("Volume & value", "Delivered GMV", "SUM gross_merchandise_vnd on delivered orders. Before discount; not platform revenue.", "Order cohort."),
    ("Volume & value", "Net Merchandise", "SUM (gross - item discount) on delivered orders. Refunds not deducted.", "Order cohort."),
    ("Volume & value", "Delivered AOV", "Net Merchandise / Delivered Orders. BLANK if no delivered order.", "Same scope as numerator and denominator."),
    ("Volume & value", "Cancellation Rate", "Cancelled orders / Orders Placed.", "Order cohort; latest month not yet stable."),
    ("Fulfillment", "On-time Delivery Rate", "Delivered with delivered_at <= promised_at / delivered orders.", "By delivery date; in-transit excluded from denominator."),
    ("Fulfillment", "Late Rate (order cohort)", "(Delivered late + overdue backlog) / (delivered + overdue backlog). Overdue backlog COUNTS AS LATE.", "By order date/week. Used for carrier trends and root cause."),
    ("Fulfillment", "Overdue Backlog", "In-transit shipments with promised_at before snapshot.", "As of 2026-07-01 00:00. Not-yet-due in-transit is not late."),
    ("Fulfillment", "Seller Processing P50 / P90", "handed_over_at - confirmed_at, median and P90, hours.", "Handed-over shipments."),
    ("Fulfillment", "Transit P50 / P90", "delivered_at - handed_over_at, median and P90, hours.", "Delivered shipments."),
    ("Fulfillment", "SLA days", "promised_at - ordered_at: 3 days intra-city, 5 days inter-city (every order).", "Intra-city = seller origin city = delivery city."),
    ("Customer", "Average Review", "AVERAGE rating and number of reviews.", "Orders with a review; no review is not 0."),
    ("Customer", "Low Rating Share", "1-2 star reviews / reviews.", "Orders with a review."),
    ("Customer", "30-day Repeat Rate", "Customers with another non-cancelled order placed in (t0, t0 + 30 days] / eligible customers. t0 = earliest delivered_at.", "Eligible = t0 + 30 days <= snapshot (end-of-period censoring)."),
    ("Cash", "Net Captured Cash", "SUM charge success - SUM refund success.", "By payment date; failed/pending excluded. Not profit."),
    ("Cash", "Shipping Funding Gap", "SUM shipping_cost - (shipping_fee - shipping_subsidy).", "Handed-over shipments only. Shipping only; not company profit."),
    ("Analysis", "Late root cause", "Each late order (incl. overdue backlog) gets exactly one group, in priority: (a) Carrier_B to Binh Duong/Can Tho from 01/04, (b) intra-city and on time if SLA = 4 days, (c) one of 18 slow sellers and processing > overall P90, (d) campaign day, (e) other.", "5,041 late orders."),
    ("Analysis", "Slow seller", "Seller with median processing >= 18h (natural gap between 14.2h and 19.5h). 18 sellers.", "All sellers have >= 269 delivered orders (threshold 200)."),
    ("Analysis", "Seller-avoidable late", "Late order that would be on time if the seller processed in the overall median (13.5h).", "Used to rank sellers (Q9)."),
    ("Analysis", "Carrier-avoidable late", "Late order that would be on time if transit did not exceed normal-operations P90 (Q1 non-campaign: 65h).", "Used to rank routes (Q9)."),
    ("Analysis", "Wilson 95% CI", "Confidence interval for a late rate; a seller is flagged only if the lower bound exceeds the overall rate.", "Seller scorecard."),
    ("Data", "Synthetic data", "All data is simulated for training. Not real Shopee operations.", "Period 2026-01-01 to 2026-06-30; snapshot 2026-07-01 00:00 (Asia/Ho_Chi_Minh); VND."),
]


def write_glossary_table() -> None:
    def q(s: str) -> str:
        return '"' + s.replace('"', '""') + '"'
    rows = ",\n".join("\t\t\t\t\t{" + ", ".join([str(i + 1)] + [q(x) for x in r]) + "}"
                      for i, r in enumerate(GLOSSARY))
    cols = [("Order", "int64"), ("Area", "string"), ("Metric", "string"), ("Definition", "string"),
            ("Scope", "string")]
    lines = ["table Glossary", f"\tlineageTag: {tag('table', 'Glossary')}", ""]
    for c, t in cols:
        lines += [f"\tcolumn {c}", f"\t\tdataType: {t}", f"\t\tlineageTag: {tag('Glossary', c)}",
                  "\t\tsummarizeBy: none", f"\t\tsourceColumn: [{c}]", "",
                  "\t\tannotation SummarizationSetBy = Automatic", ""]
    lines += ["\tpartition Glossary = calculated", "\t\tmode: import", "\t\tsource =",
              "\t\t\t\tDATATABLE (",
              '\t\t\t\t\t"Order", INTEGER, "Area", STRING, "Metric", STRING, "Definition", STRING, "Scope", STRING,',
              "\t\t\t\t\t{", rows, "\t\t\t\t\t}", "\t\t\t\t)", ""]
    (TABLES / "Glossary.tmdl").write_text("\n".join(lines), encoding="utf-8")
    print(f"[model] Glossary: {len(GLOSSARY)} rows")


def build_model() -> None:
    clean_auto_date()
    write_relationships()
    mark_date_table()
    format_ana_columns()
    add_calc_column("ana_campaign_month", "Day Type",
                    'IF ( ana_campaign_month[is_campaign], "Campaign day", "Normal day" )')
    add_calc_column("ana_campaign_late", "Day Type",
                    'IF ( ana_campaign_late[is_campaign], "Campaign day", "Normal day" )')
    add_calc_column("ana_seller_scorecard", "Seller Group",
                    'IF ( ana_seller_scorecard[is_slow_processing], "Slow processing (18)", "Normal (132)" )')
    write_measures_table()
    write_glossary_table()
    leftover = [f.name for f in DEF.rglob("*.tmdl")
                if re.search("LocalDateTable|DateTableTemplate", f.read_text(encoding="utf-8"))]
    assert not leftover, f"Còn tham chiếu auto date table: {leftover}"
    # Desktop không tự dò quan hệ mới khi refresh
    es = SM / ".pbi" / "editorSettings.json"
    if es.exists():
        d = json.loads(es.read_text(encoding="utf-8"))
        d["autodetectRelationships"] = False
        es.write_text(json.dumps(d, indent=2), encoding="utf-8")


# =====================================================================================
# 2. Report (PBIR)
# =====================================================================================
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
VC_SCHEMA = SCHEMA + "visualContainer/2.6.0/schema.json"
PAGE_SCHEMA = SCHEMA + "page/2.1.0/schema.json"
PAGES_SCHEMA = SCHEMA + "pagesMetadata/1.0.0/schema.json"

W, H = 1280, 720
INK, MUTED, ACCENT, BG_SOFT = "#1F2937", "#6B7280", "#EE4D2D", "#F3F4F6"
FOOTER = "Synthetic simulated data — not real Shopee operations · Period 01/01–30/06/2026 · Snapshot 01/07/2026 00:00 · VND"


def lit(v) -> dict:
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def M(name: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": name}}


def C(table: str, col: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def A(table: str, col: str, fn: int = 0) -> dict:
    """Aggregation: 0 Sum, 1 Avg, 3 Min, 4 Max."""
    return {"Aggregation": {"Expression": C(table, col), "Function": fn}}


def qref(f: dict) -> str:
    if "Measure" in f:
        return f"_Measures.{f['Measure']['Property']}"
    if "Column" in f:
        return f"{f['Column']['Expression']['SourceRef']['Entity']}.{f['Column']['Property']}"
    fn = {0: "Sum", 1: "Avg", 3: "Min", 4: "Max"}[f["Aggregation"]["Function"]]
    c = f["Aggregation"]["Expression"]["Column"]
    return f"{fn}({c['Expression']['SourceRef']['Entity']}.{c['Property']})"


def proj(f: dict, display: str | None = None) -> dict:
    p = {"field": f, "queryRef": qref(f), "nativeQueryRef": display or qref(f).split(".")[-1].rstrip(")")}
    if display:
        p["displayName"] = display
    return p


def title_obj(text: str, size: int = 11) -> dict:
    return {"title": [{"properties": {"show": lit(True), "text": lit(text), "fontSize": lit(size),
                                      "fontColor": {"solid": {"color": lit(INK)}}}}]}


class Page:
    def __init__(self, name: str, display: str):
        self.name, self.display, self.visuals, self.z = name, display, [], 0

    def add(self, vid: str, x, y, w, h, visual: dict, filters: dict | None = None, how: str | None = None):
        self.z += 1
        vc = {"$schema": VC_SCHEMA, "name": f"{self.name}_{vid}",
              "position": {"x": x, "y": y, "z": self.z * 1000, "height": h, "width": w, "tabOrder": self.z * 1000},
              "visual": visual}
        if filters:
            vc["filterConfig"] = filters
        if how:
            vc["howCreated"] = how
        self.visuals.append(vc)

    # ---- visual builders
    def text(self, vid, x, y, w, h, paragraphs: list[list[tuple[str, dict]]], bg: str | None = None):
        paras = []
        for runs in paragraphs:
            paras.append({"textRuns": [{"value": t, "textStyle": {"fontFamily": "Segoe UI", "color": INK,
                                                                   "fontSize": "11pt", **st}} for t, st in runs]})
        vis = {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paras}}]},
               "drillFilterOtherVisuals": True}
        if bg:
            vis["visualContainerObjects"] = {"background": [{"properties": {"show": lit(True),
                                                                            "color": {"solid": {"color": lit(bg)}},
                                                                            "transparency": lit(0)}}]}
        self.add(vid, x, y, w, h, vis)

    def card(self, vid, x, y, w, h, measure: str, label: str):
        self.add(vid, x, y, w, h, {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [proj(M(measure), label)]}}},
            "objects": {"labels": [{"properties": {"fontSize": lit(20), "color": {"solid": {"color": lit(INK)}}}}],
                        "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(9)}}]},
            "visualContainerObjects": {"background": [{"properties": {"show": lit(True),
                                                                      "color": {"solid": {"color": lit(BG_SOFT)}},
                                                                      "transparency": lit(0)}}]},
            "drillFilterOtherVisuals": True})

    def chart(self, vid, x, y, w, h, vtype: str, roles: dict[str, list[dict]], title: str,
              sort: list[tuple[dict, str]] | None = None, filters: dict | None = None, objects: dict | None = None):
        q = {"queryState": {r: {"projections": ps} for r, ps in roles.items()}}
        if sort:
            q["sortDefinition"] = {"sort": [{"field": f, "direction": d} for f, d in sort], "isDefaultSort": False}
        vis = {"visualType": vtype, "query": q, "visualContainerObjects": title_obj(title),
               "drillFilterOtherVisuals": True}
        if objects:
            vis["objects"] = objects
        self.add(vid, x, y, w, h, vis, filters)

    def button(self, vid, x, y, w, h, label: str, target: str, fill: str = ACCENT, color: str = "#FFFFFF"):
        self.add(vid, x, y, w, h, {
            "visualType": "actionButton",
            "objects": {
                "icon": [{"properties": {"shapeType": lit("blank")}, "selector": {"id": "default"}}],
                "text": [{"properties": {"show": lit(True)}},
                         {"properties": {"text": lit(label), "fontColor": {"solid": {"color": lit(color)}},
                                         "fontSize": lit(12), "bold": lit(True)},
                          "selector": {"id": "default"}}],
                "fill": [{"properties": {"show": lit(True)}},
                         {"properties": {"fillColor": {"solid": {"color": lit(fill)}}, "transparency": lit(0)},
                          "selector": {"id": "default"}}],
            },
            "visualContainerObjects": {"visualLink": [{"properties": {
                "show": lit(True), "type": lit("PageNavigation"), "navigationSection": lit(target)}}]},
            "drillFilterOtherVisuals": True}, how="InsertVisualButton")

    def chrome(self, title: str, subtitle: str, home: bool = True):
        self.text("hdr", 20, 8, 1080, 52, [[(title, {"fontSize": "20pt", "fontWeight": "bold"})],
                                           [(subtitle, {"fontSize": "10pt", "color": MUTED})]])
        if home:
            self.button("home", 1130, 14, 130, 34, "← Contents", "p01_contents", fill=INK)
        self.text("footer", 20, 692, 1240, 24, [[(FOOTER, {"fontSize": "9pt", "color": MUTED, "fontStyle": "italic"})]])

    def write(self, root: pathlib.Path):
        d = root / self.name
        (d / "visuals").mkdir(parents=True, exist_ok=True)
        (d / "page.json").write_text(json.dumps({"$schema": PAGE_SCHEMA, "name": self.name,
                                                 "displayName": self.display, "displayOption": "FitToPage",
                                                 "height": H, "width": W}, indent=2, ensure_ascii=False),
                                     encoding="utf-8")
        for v in self.visuals:
            vd = d / "visuals" / v["name"]
            vd.mkdir(parents=True, exist_ok=True)
            (vd / "visual.json").write_text(json.dumps(v, indent=2, ensure_ascii=False), encoding="utf-8")


def cat_filter(name: str, table: str, col: str, value_literal: str) -> dict:
    return {"filters": [{"name": name, "field": C(table, col), "type": "Categorical", "filter": {
        "Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}],
        "Where": [{"Condition": {"In": {
            "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}],
            "Values": [[{"Literal": {"Value": value_literal}}]]}}}]}}]}


def date_range_filter(name: str, table: str, col: str, start: str, end_excl: str) -> dict:
    colref = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}
    return {"filters": [{"name": name, "field": C(table, col), "type": "Advanced", "filter": {
        "Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}],
        "Where": [{"Condition": {"And": {
            "Left": {"Comparison": {"ComparisonKind": 2, "Left": colref,
                                    "Right": {"Literal": {"Value": f"datetime'{start}T00:00:00'"}}}},
            "Right": {"Comparison": {"ComparisonKind": 3, "Left": colref,
                                     "Right": {"Literal": {"Value": f"datetime'{end_excl}T00:00:00'"}}}}}}}]}}]}


def build_pages() -> list[Page]:
    pages = []

    # ---- 1. Contents -------------------------------------------------------------------
    p = Page("p01_contents", "Contents")
    p.text("hdr", 60, 40, 1160, 90, [
        [("Shopee Seller Performance & Fulfillment — H1 2026", {"fontSize": "24pt", "fontWeight": "bold"})],
        [("For Head of Operations, Seller Management and Commercial. Late deliveries, sellers, carriers, "
          "campaigns and cash. Each page answers questions from the brief.", {"fontSize": "11pt", "color": MUTED})]])
    nav = [("p02_exec", "Executive overview", "KPIs, root cause of late orders, the two changes that avoid 73% of them."),
           ("p03_fulfillment", "Fulfillment", "Q4–Q5: late rate by week × carrier (Carrier_B break on 01/04), route heatmap, SLA simulation."),
           ("p04_seller", "Seller", "Q3, Q9: sellers by volume vs late rate (min sample, Wilson CI), the 10 sellers to act on."),
           ("p05_campaign_cash", "Campaign & cash", "Q2, Q7: campaign vs normal days in the same month and carrier; GMV → cash reconciliation."),
           ("p06_glossary", "Glossary", "Definition, numerator/denominator and scope of every metric; limitations.")]
    for i, (target, label, desc) in enumerate(nav):
        y = 160 + i * 96
        p.button(f"nav{i+1}", 80, y, 300, 70, label, target)
        p.text(f"desc{i+1}", 400, y + 8, 820, 60, [[(desc, {"fontSize": "12pt"})]])
    p.text("footer", 20, 692, 1240, 24, [[(FOOTER, {"fontSize": "9pt", "color": MUTED, "fontStyle": "italic"})]])
    pages.append(p)

    # ---- 2. Executive ------------------------------------------------------------------
    p = Page("p02_exec", "Executive overview")
    p.chrome("Executive overview", "Whole period, all orders unless stated. On-time rate by delivery date; other KPIs by order date.")
    cards = [("Orders Placed", "Orders placed"), ("Delivered GMV", "Delivered GMV (VND)"),
             ("Delivered AOV", "Delivered AOV (VND)"), ("On-time Delivery Rate", "On-time delivery"),
             ("Cancellation Rate", "Cancellation rate"), ("Net Captured Cash", "Net captured cash (VND)"),
             ("Average Review", "Average review"), ("30-day Repeat Rate", "30-day repeat")]
    for i, (m, lbl) in enumerate(cards):
        p.card(f"card{i+1}", 20 + i * 155, 68, 148, 86, m, lbl)
    p.text("headlines", 20, 166, 560, 300, [
        [("Two changes avoid 73% of late orders", {"fontSize": "15pt", "fontWeight": "bold", "color": ACCENT})],
        [("Moving Carrier_B off routes to Binh Duong/Can Tho and setting the intra-city SLA to 4 days would avoid "
          "3,658 of 5,041 late orders. The brief's '10 sellers + 3 routes' avoids 1,065 (21%).", {})],
        [("", {})],
        [("Intra-city SLA 3 → 4 days: late rate 10.6% → 6.1%", {"fontSize": "13pt", "fontWeight": "bold"})],
        [("62% of late orders are intra-city, while intra- and inter-city transit are the same (median ~50h). "
          "The promise is 3 days vs 5 days. Trade-off: a longer promise may lower conversion (not measurable here).", {})],
        [("", {})],
        [("Carrier_B to Binh Duong/Can Tho: 93% late since 01/04", {"fontSize": "13pt", "fontWeight": "bold"})],
        [("Was 6–7% before; transit median 49h → 145h. Other carriers on the same routes ≈ 10%.", {})],
    ])
    p.chart("rootcause", 600, 166, 660, 300, "clusteredBarChart",
            {"Category": [proj(C("ana_late_root_cause", "root_cause"), "Root cause")],
             "Y": [proj(M("Late Orders (root cause)"), "Late orders")]},
            "Late orders by root cause — 5,041 incl. overdue backlog, each order in exactly one group",
            sort=[(C("ana_late_root_cause", "root_cause"), "Ascending")],
            objects={"labels": [{"properties": {"show": lit(True)}}],
                     "dataPoint": [{"properties": {"fill": {"solid": {"color": lit(ACCENT)}}}}]})
    p.chart("trend", 20, 478, 560, 206, "lineClusteredColumnComboChart",
            {"Category": [proj(C("dim_date", "year_month"), "Order month")],
             "Y": [proj(M("Orders Placed"), "Orders placed")],
             "Y2": [proj(M("Delivered AOV"), "Delivered AOV")]},
            "Q1 · Orders grow +18% Jan→Jun while AOV stays flat (growth from volume)",
            sort=[(C("dim_date", "year_month"), "Ascending")],
            filters=cat_filter("inperiod", "dim_date", "is_in_period", "true"))
    p.chart("q9", 600, 478, 660, 206, "tableEx",
            {"Values": [proj(C("ana_q9_scenarios", "scenario"), "Scenario"),
                        proj(C("ana_q9_scenarios", "component"), "Component"),
                        proj(A("ana_q9_scenarios", "n_late_avoidable"), "Late orders avoided"),
                        proj(A("ana_q9_scenarios", "pct_of_late"), "% of 5,041")]},
            "Q9 · Late orders avoided: brief answer vs practical recommendation")
    pages.append(p)

    # ---- 3. Fulfillment ----------------------------------------------------------------
    p = Page("p03_fulfillment", "Fulfillment")
    p.chrome("Fulfillment", "Late rate by ORDER week/month counts overdue backlog as late. Heatmap and slicers use ana_carrier_route_month.")
    p.chart("weekly", 20, 68, 800, 300, "lineChart",
            {"Category": [proj(C("ana_carrier_weekly", "order_week"), "Order week")],
             "Series": [proj(C("ana_carrier_weekly", "carrier"), "Carrier")],
             "Y": [proj(M("Weekly Late Rate"), "Late rate")]},
            "Q5 · Late rate by order week × carrier — Carrier_B breaks in the week of 30/03 (first late orders 01/04)",
            sort=[(C("ana_carrier_weekly", "order_week"), "Ascending")],
            filters=date_range_filter("fullweeks", "ana_carrier_weekly", "order_week", "2026-01-05", "2026-06-29"))
    fill_rule = {"FillRule": {"Input": M("Route Late Rate"), "FillRule": {"linearGradient2": {
        "min": {"color": {"Literal": {"Value": "'#FFFFFF'"}}},
        "max": {"color": {"Literal": {"Value": "'#D64550'"}}},
        "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}
    p.chart("heatmap", 840, 68, 420, 300, "pivotTable",
            {"Rows": [proj(C("ana_carrier_route_month", "origin_city"), "Origin")],
             "Columns": [proj(C("ana_carrier_route_month", "delivery_city"), "Destination")],
             "Values": [proj(M("Route Late Rate"), "Late rate")]},
            "Route heatmap · late rate origin × destination",
            objects={"values": [{"properties": {"backColor": {"solid": {"color": {"expr": fill_rule}}}},
                                 "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                                              "metadata": "_Measures.Route Late Rate"}}]})
    p.chart("slc_carrier", 840, 376, 205, 110, "slicer",
            {"Values": [proj(C("ana_carrier_route_month", "carrier"), "Carrier (heatmap)")]}, "Carrier (heatmap)")
    p.chart("slc_month", 1055, 376, 205, 110, "slicer",
            {"Values": [proj(C("ana_carrier_route_month", "ordered_month"), "Order month (heatmap)")]},
            "Order month (heatmap)")
    p.chart("sla", 20, 378, 400, 306, "clusteredColumnChart",
            {"Category": [proj(C("ana_sla_simulation", "route_type"), "Route type")],
             "Y": [proj(A("ana_sla_simulation", "late_rate_current", 1), "Current SLA (3d / 5d)"),
                   proj(A("ana_sla_simulation", "late_rate_if_sla_4d", 1), "If SLA = 4 days"),
                   proj(A("ana_sla_simulation", "late_rate_if_sla_5d", 1), "If SLA = 5 days")]},
            "Q4 · Same transit, different promise: late rate under SLA scenarios (excl. Carrier_B BD/CT)",
            objects={"labels": [{"properties": {"show": lit(True)}}]})
    fcards = [("On-time Delivery Rate", "On-time delivery"), ("Overdue Backlog", "Overdue backlog"),
              ("Processing P50 (h)", "Processing P50 (h)"), ("Processing P90 (h)", "Processing P90 (h)"),
              ("Transit P50 (h)", "Transit P50 (h)"), ("Transit P90 (h)", "Transit P90 (h)")]
    for i, (m, lbl) in enumerate(fcards):
        p.card(f"card{i+1}", 435 + (i % 2) * 197, 378 + (i // 2) * 104, 190, 96, m, lbl)
    p.chart("routes", 840, 494, 420, 190, "tableEx",
            {"Values": [proj(C("ana_route_scorecard", "route"), "Route"),
                        proj(A("ana_route_scorecard", "late_rate", 1), "Late rate"),
                        proj(A("ana_route_scorecard", "n_carrier_avoidable"), "Carrier-avoidable"),
                        proj(C("ana_route_scorecard", "top_avoidable_carrier"), "Main carrier")]},
            "Q9 · Routes ranked by carrier-avoidable late orders",
            sort=[(A("ana_route_scorecard", "n_carrier_avoidable"), "Descending")])
    pages.append(p)

    # ---- 4. Seller ---------------------------------------------------------------------
    p = Page("p04_seller", "Seller")
    p.chrome("Seller", "All 150 sellers have ≥ 269 delivered orders (minimum sample 200), so no seller is ranked on a handful of orders.")
    p.chart("scatter_vol", 20, 68, 620, 370, "scatterChart",
            {"Category": [proj(C("ana_seller_scorecard", "seller_id"), "Seller")],
             "Series": [proj(C("ana_seller_scorecard", "Seller Group"), "Seller group")],
             "X": [proj(A("ana_seller_scorecard", "n_delivered"), "Delivered orders")],
             "Y": [proj(A("ana_seller_scorecard", "late_rate", 1), "Late rate")]},
            "Q3 · Delivered orders vs late rate per seller — 18 slow sellers sit at 24–30%")
    p.chart("scatter_proc", 660, 68, 600, 370, "scatterChart",
            {"Category": [proj(C("ana_seller_scorecard", "seller_id"), "Seller")],
             "Series": [proj(C("ana_seller_scorecard", "Seller Group"), "Seller group")],
             "X": [proj(A("ana_seller_scorecard", "processing_p50_h", 1), "Processing P50 (h)")],
             "Y": [proj(A("ana_seller_scorecard", "late_rate", 1), "Late rate")]},
            "Q4 · Processing median vs late rate — gap between 14.2h and 19.5h, no seller in between")
    p.chart("top10", 20, 450, 1240, 234, "tableEx",
            {"Values": [proj(A("ana_seller_scorecard", "priority_rank", 3), "Rank"),
                        proj(C("ana_seller_scorecard", "seller_id"), "Seller"),
                        proj(A("ana_seller_scorecard", "n_delivered"), "Delivered"),
                        proj(A("ana_seller_scorecard", "late_rate", 1), "Late rate"),
                        proj(A("ana_seller_scorecard", "late_rate_ci_low", 1), "CI low"),
                        proj(A("ana_seller_scorecard", "late_rate_ci_high", 1), "CI high"),
                        proj(A("ana_seller_scorecard", "processing_p50_h", 1), "Processing P50 (h)"),
                        proj(A("ana_seller_scorecard", "processing_p90_h", 1), "Processing P90 (h)"),
                        proj(A("ana_seller_scorecard", "n_seller_avoidable"), "Seller-avoidable late"),
                        proj(A("ana_seller_scorecard", "avg_rating", 1), "Avg rating")]},
            "Q9 · The 10 sellers to act on — ranked by seller-avoidable late orders (Wilson 95% CI on late rate)",
            sort=[(A("ana_seller_scorecard", "priority_rank", 3), "Ascending")],
            filters=cat_filter("selected", "ana_seller_scorecard", "is_selected", "true"))
    pages.append(p)

    # ---- 5. Campaign & cash ------------------------------------------------------------
    p = Page("p05_campaign_cash", "Campaign & cash")
    p.chrome("Campaign & cash", "Campaign = 6 shopping events (X.X), 3 days each. Comparisons are within the same month; late rate excludes Carrier_B to BD/CT.")
    p.chart("opd", 20, 68, 400, 290, "clusteredColumnChart",
            {"Category": [proj(C("ana_campaign_month", "ordered_month"), "Order month")],
             "Series": [proj(C("ana_campaign_month", "Day Type"), "Day type")],
             "Y": [proj(M("Campaign Orders per Day"), "Orders per day")]},
            "Q2 · Orders per day: campaign 2.9× normal in every month",
            sort=[(C("ana_campaign_month", "ordered_month"), "Ascending")])
    p.chart("cancel", 440, 68, 400, 290, "clusteredColumnChart",
            {"Category": [proj(C("ana_campaign_month", "ordered_month"), "Order month")],
             "Series": [proj(C("ana_campaign_month", "Day Type"), "Day type")],
             "Y": [proj(M("Campaign Cancellation Rate"), "Cancellation rate")]},
            "Q2 · Cancellation rate: 6.3% campaign vs 4.3% normal",
            sort=[(C("ana_campaign_month", "ordered_month"), "Ascending")])
    p.chart("late", 860, 68, 400, 290, "clusteredColumnChart",
            {"Category": [proj(C("ana_campaign_late", "carrier"), "Carrier")],
             "Series": [proj(C("ana_campaign_late", "Day Type"), "Day type")],
             "Y": [proj(M("Campaign Late Rate"), "Late rate")]},
            "Q2 · Late rate within each carrier: 2.3–2.8× on campaign days (transit +24h)",
            objects={"labels": [{"properties": {"show": lit(True)}}]})
    p.chart("recon", 20, 370, 1240, 200, "tableEx",
            {"Values": [proj(C("ana_cash_reconciliation", "order_status"), "Order status"),
                        proj(A("ana_cash_reconciliation", "n_orders"), "Orders"),
                        proj(A("ana_cash_reconciliation", "gross_merchandise_vnd"), "Gross merchandise"),
                        proj(A("ana_cash_reconciliation", "item_discount_vnd"), "Item discount"),
                        proj(A("ana_cash_reconciliation", "net_merchandise_vnd"), "Net merchandise"),
                        proj(A("ana_cash_reconciliation", "customer_due_vnd"), "Customer due"),
                        proj(A("ana_cash_reconciliation", "charge_success_vnd"), "Charged (success)"),
                        proj(A("ana_cash_reconciliation", "refund_cancelled_vnd"), "Refund: cancelled"),
                        proj(A("ana_cash_reconciliation", "refund_partial_return_vnd"), "Refund: return"),
                        proj(A("ana_cash_reconciliation", "net_captured_vnd"), "Net captured"),
                        proj(A("ana_cash_reconciliation", "due_not_charged_vnd"), "Due not charged")]},
            "Q7 · Reconciliation (VND): gross → net merchandise → customer due → charged → refunds → net captured cash")
    for i, (m, lbl) in enumerate([("Charge Success", "Charged, success (VND)"), ("Refund Success", "Refunded, success (VND)"),
                                  ("Net Captured Cash", "Net captured cash (VND)"),
                                  ("Shipping Funding Gap", "Shipping funding gap (VND)")]):
        p.card(f"card{i+1}", 20 + i * 312, 582, 304, 100, m, lbl)
    pages.append(p)

    # ---- 6. Glossary -------------------------------------------------------------------
    p = Page("p06_glossary", "Glossary")
    p.chrome("Glossary", "Definition, numerator / denominator and scope of every metric used in this report.")
    p.chart("glossary", 20, 68, 1240, 470, "tableEx",
            {"Values": [proj(C("Glossary", "Area"), "Area"), proj(C("Glossary", "Metric"), "Metric"),
                        proj(C("Glossary", "Definition"), "Definition"), proj(C("Glossary", "Scope"), "Scope / filter")]},
            "Metric definitions", sort=[(A("Glossary", "Order", 3), "Ascending")])
    p.text("limits", 20, 548, 1240, 136, [
        [("Limitations", {"fontSize": "12pt", "fontWeight": "bold"})],
        [("• Synthetic data: the root-cause split leaves group (e) 'Other' at 0 because the simulator generated late orders "
          "from exactly these mechanisms. Real data would always have a residual, and the priority order would change the split.", {})],
        [("• Correlation ≠ causation (e.g., late delivery vs rating). SLA change: the effect on conversion cannot be measured "
          "(no funnel data). No commission, inventory or acquisition cost data.", {})],
        [("• June cohort is not mature (713 open orders at snapshot); 30-day repeat excludes customers without 30 days of observation.", {})],
    ])
    pages.append(p)
    return pages


def build_report() -> None:
    pages_dir = RPT / "pages"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    pages_dir.mkdir(parents=True)
    pages = build_pages()
    for p in pages:
        p.write(pages_dir)
    (pages_dir / "pages.json").write_text(json.dumps({
        "$schema": PAGES_SCHEMA, "pageOrder": [p.name for p in pages], "activePageName": pages[0].name},
        indent=2), encoding="utf-8")
    print(f"[report] {len(pages)} pages, {sum(len(p.visuals) for p in pages)} visuals")


if __name__ == "__main__":
    build_model()
    build_report()
