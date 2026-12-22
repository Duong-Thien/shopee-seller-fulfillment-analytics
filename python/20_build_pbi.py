"""
20_build_pbi.py — Sinh/chỉnh Power BI project (PBIP: TMDL + PBIR) bằng code. Chạy lại được nhiều lần.

Điều kiện: pbi/Shopee.pbip đã được tạo bằng Power BI Desktop (Import mode, 24 bảng Dan_Shopee_mart).

Script làm:
  Semantic model (pbi/Shopee.SemanticModel/definition)
    1. Tắt Auto date/time; xóa LocalDateTable_* / DateTableTemplate_* và mọi variation trỏ tới chúng.
    2. Viết lại relationships.tmdl: star một chiều dim → fact. dim_date active với ordered_date,
       inactive với delivered_date / payment_date (dùng USERELATIONSHIP trong measure). ana_* không nối,
       trừ ana_carrier_weekly / ana_carrier_route_month → dim_carrier, dim_date (cho slicer trang Fulfillment).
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
    # bảng phân tích có grain carrier × thời gian: nối dim để slicer Tháng/Carrier trang Fulfillment lọc đúng
    ("ana_carrier_weekly.carrier", "dim_carrier.carrier", True),
    ("ana_carrier_weekly.order_week", "dim_date.date_day", True),
    ("ana_carrier_route_month.carrier", "dim_carrier.carrier", True),
    ("ana_carrier_route_month.ordered_month", "dim_date.date_day", True),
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


CASH_COLS = ("gross_merchandise_vnd", "item_discount_vnd", "net_merchandise_vnd", "customer_due_vnd",
             "charge_success_vnd", "refund_cancelled_vnd", "refund_partial_return_vnd", "net_captured_vnd",
             "not_collected_vnd")


def bn_col(c: str) -> str:
    return c.removesuffix("_vnd") + " (bn)"


def add_calc_column(table: str, name: str, expr: str, dtype: str = "string", fmt: str | None = None) -> None:
    f = TABLES / f"{table}.tmdl"
    s = f.read_text(encoding="utf-8")
    # Desktop bỏ dấu nháy khi tên không có khoảng trắng: kiểm cả hai dạng
    pat = rf"^\tcolumn '?{re.escape(name)}'? = .*$"
    if re.search(pat, s, re.M):   # đã có: cập nhật biểu thức (giữ lineageTag)
        s2 = re.sub(pat, lambda _: f"\tcolumn '{name}' = {expr}", s, count=1, flags=re.M)
        if s2 != s:
            f.write_text(s2, encoding="utf-8")
        return
    fmt_line = f"\t\tformatString: {fmt}\n" if fmt else ""
    block = (f"\tcolumn '{name}' = {expr}\n\t\tdataType: {dtype}\n{fmt_line}\t\tlineageTag: {tag(table, name)}\n"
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
    ("Seller Late Rate", "DIVIDE ( SUM ( ana_seller_month[n_late] ), SUM ( ana_seller_month[n_delivered] ) )",
     "0.0%", F_ANA, "Late / delivered orders by seller tier, fulfillment model or month (ana_seller_month, order cohort)."),
    ("Campaign Late Rate",
     "DIVIDE ( SUM ( ana_campaign_late[n_late] ), SUM ( ana_campaign_late[n_delivered] ) )", "0.0%", F_ANA,
     "Late / delivered, campaign vs normal days, excl. Carrier_B to BD/CT from 01/04."),
]


F_CMP = "6. Change vs Jan-Mar"
def extra_measures() -> list[tuple[str, str, str, str, str]]:
    return [
    ("Scenario Color",
     f'IF ( LEFT ( SELECTEDVALUE ( ana_q9_scenarios[scenario] ), 1 ) = "B", "{GOOD}", "{COMPARE}" )', "", F_ANA,
     "Bar color on the Executive scenario chart: B (larger effect) green, A grey."),
    ]
# (measure, kiểu: "rate" → điểm %, "value" → %, tăng là tốt?)
COMPARE_KPIS = [("On-time Delivery Rate", "rate", True), ("Orders Placed", "value", True),
                ("Delivered GMV", "value", True), ("Delivered AOV", "value", True),
                ("Cancellation Rate", "rate", False), ("30-day Repeat Rate", "rate", True)]


def compare_measures() -> list[tuple[str, str, str, str, str]]:
    out = []
    for m, kind, up_good in COMPARE_KPIS:
        a, b = f"[{m} (Jan-Mar)]", f"[{m} (Apr-Jun)]"
        delta = f"( {b} - {a} ) * 100" if kind == "rate" else f"DIVIDE ( {b} - {a}, {a} )"
        fmt = 'FORMAT ( ABS ( _d ), "0.0" ) & " pp"' if kind == "rate" else 'FORMAT ( ABS ( _d ), "0.0%" )'
        flat = "0.5" if kind == "rate" else "0.01"
        better = "_d > 0" if up_good else "_d < 0"
        head = (f"VAR _a = {a} VAR _b = {b} VAR _d = {delta} VAR _flat = ABS ( _d ) < {flat} RETURN "
                "IF ( ISBLANK ( _a ) || ISBLANK ( _b ), BLANK (), ")
        out += [
            (f"{m} (Jan-Mar)", f"CALCULATE ( [{m}], dim_date[month_num] IN {{ 1, 2, 3 }} )", "", F_CMP,
             f"{m}, orders/deliveries in Jan–Mar (comparison baseline; no targets in the data)."),
            (f"{m} (Apr-Jun)", f"CALCULATE ( [{m}], dim_date[month_num] IN {{ 4, 5, 6 }} )", "", F_CMP,
             f"{m}, Apr–Jun."),
            (f"{m} vs Jan-Mar", head + 'IF ( _flat, "≈ flat", IF ( _d > 0, "▲ ", "▼ " ) & ' + fmt +
             f' ) & " vs Jan–Mar" & IF ( _flat, "", IF ( {better}, ", better", ", worse" ) ) )', "", F_CMP,
             f"Change Apr–Jun vs Jan–Mar for {m}, with arrow and better/worse."),
            (f"{m} vs Jan-Mar color", head + f'IF ( _flat, "{MUTED}", IF ( {better}, "{GOOD}", "{BAD}" ) ) )', "",
             F_CMP, "Font color for the change line: green = better, red = worse, grey = flat."),
        ]
    return out


def write_measures_table() -> None:
    lines = ["table _Measures", f"\tlineageTag: {tag('table', '_Measures')}", ""]
    for name, dax, fmt, folder, desc in MEASURES + compare_measures() + extra_measures():
        lines += [f"\t/// {desc}", f"\tmeasure '{name}' = {dax}"] + \
                 ([f"\t\tformatString: {fmt}"] if fmt else []) + \
                 [f"\t\tdisplayFolder: {folder}", f"\t\tlineageTag: {tag('measure', name)}", ""]
    lines += ["\tcolumn _", "\t\tdataType: int64", "\t\tisHidden", "\t\tformatString: 0",
              f"\t\tlineageTag: {tag('_Measures', 'col')}", "\t\tsummarizeBy: none", "\t\tisNameInferred",
              "\t\tsourceColumn: [_]", "", "\t\tannotation SummarizationSetBy = Automatic", "",
              "\tpartition _Measures = calculated", "\t\tmode: import", "\t\tsource = ROW ( \"_\", 0 )", "",
              "\tannotation PBI_Id = 0", ""]
    (TABLES / "_Measures.tmdl").write_text("\n".join(lines), encoding="utf-8")
    print(f"[model] _Measures: {len(MEASURES) + len(compare_measures()) + len(extra_measures())} measures")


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
    ("Analysis", "Slow seller", "Seller with whole-period median processing >= 18h. 18 sellers: ~13h in Jan–Mar like everyone else, ~58h from 1 Apr.", "All sellers have >= 269 delivered orders (threshold 200)."),
    ("Analysis", "Seller-avoidable late", "Late order that would be on time if the seller processed in the overall median (13.5h).", "Used to rank sellers."),
    ("Analysis", "Carrier-avoidable late", "Late order that would be on time if transit did not exceed normal-operations P90 (Jan–Mar, normal days: 65h).", "Used to rank routes."),
    ("Analysis", "Wilson 95% CI", "Confidence interval for a late rate; a seller is flagged only if the lower bound exceeds the overall rate.", "Seller scorecard."),
    ("Analysis", "Change vs Jan–Mar", "Apr–Jun value vs Jan–Mar value: points (pp) for rates, % for counts and VND. Shown with ▲/▼ and 'better'/'worse'; green = better, red = worse, grey ≈ flat (within ±0.5 pp or ±1%).", "No targets in the data, so Jan–Mar is the baseline. Same date role as the KPI."),
    ("Data", "Synthetic data", "All data is simulated for training. Not real Shopee operations.", "Period 2026-01-01 to 2026-06-30; snapshot 2026-07-01 00:00 (Asia/Ho_Chi_Minh); VND."),
]


def write_glossary_table() -> None:
    def q(s: str) -> str:
        return '"' + s.replace('"', '""') + '"'
    # Area sắp theo thứ tự xuất hiện trong GLOSSARY (Volume → Fulfillment → Customer → Cash → Analysis → Data)
    area_order = {a: i + 1 for i, a in enumerate(dict.fromkeys(r[0] for r in GLOSSARY))}
    rows = ",\n".join("\t\t\t\t\t{" + ", ".join([str(i + 1), str(area_order[r[0]])] + [q(x) for x in r]) + "}"
                      for i, r in enumerate(GLOSSARY))
    cols = [("Order", "int64"), ("AreaOrder", "int64"), ("Area", "string"), ("Metric", "string"),
            ("Definition", "string"), ("Scope", "string")]
    sort_by = {"Area": "AreaOrder", "Metric": "Order"}
    lines = ["table Glossary", f"\tlineageTag: {tag('table', 'Glossary')}", ""]
    for c, t in cols:
        extra = ([f"\t\tsortByColumn: {sort_by[c]}"] if c in sort_by else []) + \
                (["\t\tisHidden"] if c in ("Order", "AreaOrder") else [])
        lines += [f"\tcolumn {c}", f"\t\tdataType: {t}", *extra, f"\t\tlineageTag: {tag('Glossary', c)}",
                  "\t\tsummarizeBy: none", f"\t\tsourceColumn: [{c}]", "",
                  "\t\tannotation SummarizationSetBy = Automatic", ""]
    lines += ["\tpartition Glossary = calculated", "\t\tmode: import", "\t\tsource =",
              "\t\t\t\tDATATABLE (",
              '\t\t\t\t\t"Order", INTEGER, "AreaOrder", INTEGER, "Area", STRING, "Metric", STRING, '
              '"Definition", STRING, "Scope", STRING,',
              "\t\t\t\t\t{", rows, "\t\t\t\t\t}", "\t\t\t\t)", ""]
    (TABLES / "Glossary.tmdl").write_text("\n".join(lines), encoding="utf-8")
    print(f"[model] Glossary: {len(GLOSSARY)} rows")


# ---- trang Action: mỗi hành động có vấn đề, đối tượng, người phụ trách, baseline, cửa sổ đo, guardrail
ACTIONS = [
    ("1", "Carrier_B to Binh Duong / Can Tho: 93% late since 01/04 (6–7% before), 1,530 late orders",
     "Route BD/CT deliveries to Carrier_A / SPX; escalate with Carrier_B on what changed on 01/04",
     "Head of Operations", "93% late; median transit 145h", "Weekly late rate, carrier × province, 4 weeks",
     "Other carriers stay ≤ 10% late; shipping cost per order"),
    ("2", "Intra-city promise of 3 days: 37.5% late vs same ~50h transit as inter-city, 2,128 late orders",
     "A/B test a 4-day intra-city promise in 1–2 cities",
     "Commercial + Operations", "37.5% intra-city late; 10.6% overall", "Intra-city late rate, 4–6 weeks",
     "Conversion and orders per day in test cities"),
    ("3", "10 slow sellers: 564 seller-avoidable late orders; hand-over median ~13h → ~58h from 1 Apr",
     "Hand-over target ≤ 24h; coach, then apply seller penalty policy",
     "Seller Management", "Processing P90 ~70h", "Processing P90 < 21h, 6 weeks",
     "Cancellation rate of the same sellers"),
    ("4", "Campaign days: 2.9× orders/day, late 2.3–2.8× within each carrier (transit +24h)",
     "Pre-book carrier capacity for the next event, or extend the promise on event days",
     "Operations + Commercial", "13–15% late on event days vs 5–6%", "Event-day late rate at the next event",
     "Orders per day on the event"),
    ("5", "Cancellations 6.3% on campaign days vs 4.3%; data has no cancel reason or actor",
     "Start logging cancel reason and who cancels; review after one event",
     "Commercial + Data", "6.3% campaign cancellation", "Cancellation by reason, next event",
     "No added checkout steps"),
]


def write_actions_table() -> None:
    def q(x: str) -> str:
        return '"' + x.replace('"', '""') + '"'
    cols = ["Priority", "Issue (evidence)", "Action", "Owner", "Baseline", "Measure and window", "Guardrail"]
    rows = ",\n".join("\t\t\t\t\t{" + ", ".join(q(x) for x in r) + "}" for r in ACTIONS)
    lines = ["table Actions", f"\tlineageTag: {tag('table', 'Actions')}", ""]
    for c in cols:
        lines += [f"\tcolumn '{c}'", "\t\tdataType: string", f"\t\tlineageTag: {tag('Actions', c)}",
                  "\t\tsummarizeBy: none", f"\t\tsourceColumn: [{c}]", "",
                  "\t\tannotation SummarizationSetBy = Automatic", ""]
    lines += ["\tpartition Actions = calculated", "\t\tmode: import", "\t\tsource =", "\t\t\t\tDATATABLE (",
              "\t\t\t\t\t" + ", ".join(f'"{c}", STRING' for c in cols) + ",",
              "\t\t\t\t\t{", rows, "\t\t\t\t\t}", "\t\t\t\t)", ""]
    (TABLES / "Actions.tmdl").write_text("\n".join(lines), encoding="utf-8")
    mf = DEF / "model.tmdl"
    m = mf.read_text(encoding="utf-8")
    if "ref table Actions" not in m:
        m = m.replace("ref table Glossary", "ref table Glossary\nref table Actions", 1)
        mf.write_text(m, encoding="utf-8")
    print(f"[model] Actions: {len(ACTIONS)} rows")


def ensure_column(table: str, col: str, dtype: str, fmt: str) -> None:
    """Thêm vào TMDL cột mới mà model dbt ana_* đã thêm vào bảng BQ."""
    f = TABLES / f"{table}.tmdl"
    s = f.read_text(encoding="utf-8")
    if any(n == col for _, _, n in column_blocks(s)):
        return
    block = (f"\tcolumn {col}\n\t\tdataType: {dtype}\n\t\tformatString: {fmt}\n\t\tlineageTag: {tag(table, col)}\n"
             f"\t\tsummarizeBy: none\n\t\tsourceColumn: {col}\n\n\t\tannotation SummarizationSetBy = Automatic\n\n")
    f.write_text(s.replace("\tpartition ", block + "\tpartition ", 1), encoding="utf-8")


def rename_column(table: str, old: str, new: str) -> None:
    f = TABLES / f"{table}.tmdl"
    s = f.read_text(encoding="utf-8")
    s2 = s.replace(f"\tcolumn {old}\n", f"\tcolumn {new}\n").replace(f"sourceColumn: {old}\n", f"sourceColumn: {new}\n")
    if s2 != s:
        f.write_text(s2, encoding="utf-8")


# ---- bảng mới từ dbt (marts/analysis): khai báo cột ở đây, script tự viết TMDL + partition BigQuery
TMDL_TYPES = {"str": "string", "int": "int64", "float": "double", "bool": "boolean", "date": "dateTime"}
NEW_TABLES: dict[str, list[tuple[str, str]]] = {
    "ana_seller_month": [
        ("seller_id", "str"), ("ordered_month", "date"), ("seller_tier", "str"), ("fulfillment_model", "str"),
        ("main_category", "str"), ("is_slow_processing", "bool"), ("n_orders", "int"), ("n_cancelled", "int"),
        ("cancellation_rate", "float"), ("n_delivered", "int"), ("n_late", "int"), ("late_rate", "float"),
        ("delivered_gmv_vnd", "int"), ("processing_p50_h", "float"), ("n_reviews", "int"), ("avg_rating", "float")],
    "ana_category_mix": [
        ("category", "str"), ("n_orders", "int"), ("share_orders", "float"), ("item_gmv_vnd", "int"),
        ("share_item_gmv", "float"), ("units", "int"), ("discount_rate", "float"), ("n_cancelled", "int"),
        ("cancellation_rate", "float"), ("n_delivered", "int"), ("n_late", "int"), ("late_rate", "float"),
        ("n_reviews", "int"), ("avg_rating", "float")],
    "ana_campaign_promo": [
        ("campaign", "str"), ("sort_date", "date"), ("list_discount_rate", "float"), ("subsidy_cap_vnd", "int"),
        ("n_days", "int"), ("n_orders", "int"), ("orders_per_day", "float"), ("gmv_vnd", "int"),
        ("item_discount_vnd", "int"), ("discount_rate", "float"), ("shipping_fee_vnd", "int"),
        ("shipping_subsidy_vnd", "int"), ("subsidy_per_order_vnd", "float"), ("subsidy_share_of_fee", "float"),
        ("shipping_funding_gap_vnd", "int"), ("cancellation_rate", "float")],
    "ana_customer_orders": [
        ("orders_bucket_sort", "int"), ("orders_per_customer", "str"), ("n_customers", "int"),
        ("share_customers", "float"), ("n_orders", "int"), ("share_orders", "float"),
        ("n_customers_2plus_delivered", "int")],
    "ana_commercial_checks": [
        ("sort_order", "int"), ("check_name", "str"), ("result", "str"), ("n_exceptions", "int"), ("note", "str")],
    "ana_rating_confounding": [
        ("sort_key", "int"), ("dim_order", "int"), ("dimension", "str"), ("segment", "str"), ("segment_label", "str"),
        ("n_reviews", "int"), ("n_reviews_late", "int"), ("avg_rating_on_time", "float"),
        ("avg_rating_late", "float"), ("rating_gap", "float")],
}
# cột hiển thị sắp theo cột khác (bảng, cột, cột sắp)
SORT_BY = [("ana_campaign_promo", "campaign", "sort_date"),
           ("ana_customer_orders", "orders_per_customer", "orders_bucket_sort"),
           ("ana_commercial_checks", "check_name", "sort_order"),
           ("ana_rating_confounding", "segment_label", "sort_key")]
# cột mới thêm vào bảng ana_* đã có (bảng, cột, kiểu)
NEW_COLUMNS = [("ana_seller_scorecard", "late_rate_jan_mar", "float"),
               ("ana_seller_scorecard", "late_rate_apr_jun", "float")]


def add_bq_table(name: str, cols: list[tuple[str, str]]) -> None:
    """Viết TMDL cho bảng Dan_Shopee_mart.<name> (Import). Bảng đã có thì giữ nguyên (Desktop có thể đã thêm annotation)."""
    assert name.startswith("ana_")
    f = TABLES / f"{name}.tmdl"
    if not f.exists():
        lines = [f"table {name}", f"\tlineageTag: {tag('table', name)}", ""]
        for c, t in cols:
            lines += [f"\tcolumn {c}", f"\t\tdataType: {TMDL_TYPES[t]}"]
            if t == "date":
                lines.append("\t\tformatString: Long Date")
            lines += [f"\t\tlineageTag: {tag(name, c)}",
                      f"\t\tsummarizeBy: {'sum' if t == 'int' else 'none'}", f"\t\tsourceColumn: {c}", "",
                      "\t\tannotation SummarizationSetBy = Automatic", ""]
            if t == "date":
                lines += ["\t\tannotation UnderlyingDateTimeDataType = Date", ""]
        lines += [f"\tpartition {name} = m", "\t\tmode: import", "\t\tsource =",
                  "\t\t\t\tlet",
                  '\t\t\t\t    Source = GoogleBigQuery.Database([BillingProject="jda-k1"]),',
                  '\t\t\t\t    #"jda-k1" = Source{[Name="jda-k1"]}[Data],',
                  '\t\t\t\t    Dan_Shopee_mart_Schema = #"jda-k1"{[Name="Dan_Shopee_mart",Kind="Schema"]}[Data],',
                  f'\t\t\t\t    {name}_Table = Dan_Shopee_mart_Schema{{[Name="{name}",Kind="Table"]}}[Data]',
                  "\t\t\t\tin", f"\t\t\t\t    {name}_Table", ""]
        f.write_text("\n".join(lines), encoding="utf-8")
        print(f"[model] new table {name}: {len(cols)} columns")
    mf = DEF / "model.tmdl"
    m = mf.read_text(encoding="utf-8")
    if f"ref table {name}\n" not in m:
        m = m.replace("ref table _Measures", f"ref table {name}\nref table _Measures", 1)
        mf.write_text(m, encoding="utf-8")


NO_SUM = re.compile(r"(rate|share|pct_|_ci_|_h$|^avg_|priority_rank|row_order|sort_order|orders_per_day|"
                    r"n_late_avoidable)")


def no_summarize_ana() -> None:
    """Cột tỷ lệ/thứ hạng/giờ trong ana_* không được tự cộng (dòng Total chỉ cộng cột đếm)."""
    for f in TABLES.glob("ana_*.tmdl"):
        s = f.read_text(encoding="utf-8")
        for _, _, col in column_blocks(s):
            if NO_SUM.search(col):
                set_column_prop(f.stem, col, "summarizeBy: none", "summarizeBy")


def build_model() -> None:
    clean_auto_date()
    for name, cols in NEW_TABLES.items():
        add_bq_table(name, cols)
    for table, col, t in NEW_COLUMNS:
        ensure_column(table, col, TMDL_TYPES[t], "0.0%" if t == "float" else "0")
    write_relationships()
    mark_date_table()
    rename_column("ana_cash_reconciliation", "due_not_charged_vnd", "not_collected_vnd")
    ensure_column("ana_q9_scenarios", "row_order", "int64", "0")
    format_ana_columns()
    for table, col, by in SORT_BY:
        set_column_prop(table, col, f"sortByColumn: {by}", "sortByColumn")
    for col in ("avg_rating_on_time", "avg_rating_late", "rating_gap"):
        set_column_prop("ana_rating_confounding", col, "formatString: 0.00", "formatString")
    set_column_prop("ana_category_mix", "avg_rating", "formatString: 0.00", "formatString")
    set_column_prop("ana_seller_scorecard", "priority_rank", "formatString: 0", "formatString")
    set_column_prop("ana_route_scorecard", "priority_rank", "formatString: 0", "formatString")
    no_summarize_ana()
    add_calc_column("ana_late_root_cause", "Cause",
                    'SWITCH ( ana_late_root_cause[root_cause_code], "a", "Carrier_B → Binh Duong/Can Tho (from 01/04)", '
                    '"b", "Intra-city SLA 3 days", "c", "18 slow sellers, processing > P90", "d", "Campaign day", "Other" )')
    set_column_prop("ana_late_root_cause", "Cause", "sortByColumn: sort_order", "sortByColumn")
    for table, col, name in (("dim_carrier", "carrier", "Carrier display"),
                             ("ana_campaign_late", "carrier", "Carrier display"),
                             ("ana_route_scorecard", "top_avoidable_carrier", "Main carrier display")):
        add_calc_column(table, name, 'SWITCH ( ' + f"{table}[{col}]" + ', "Carrier_A_SIM", "Carrier A", "Carrier_B_SIM", "Carrier B", "SPX_SIM", "SPX", ' + f"{table}[{col}]" + ' )')
    add_calc_column("ana_seller_scorecard", "Seller display", '"Seller " & RIGHT ( ana_seller_scorecard[seller_id], 3 )')
    add_calc_column("dim_date", "Month", 'FORMAT ( dim_date[date_day], "MMM" )')
    set_column_prop("dim_date", "Month", "sortByColumn: month_num", "sortByColumn")
    add_calc_column("ana_campaign_month", "Month", 'FORMAT ( ana_campaign_month[ordered_month], "MMM" )')
    set_column_prop("ana_campaign_month", "Month", "sortByColumn: ordered_month", "sortByColumn")
    add_calc_column("ana_q9_scenarios", "Scenario label",
                    'IF ( LEFT ( ana_q9_scenarios[scenario], 1 ) = "A", "A · 10 sellers + 3 routes", '
                    '"B · Carrier_B off BD/CT + intra-city 4d" ) & " · " & '
                    'FORMAT ( ana_q9_scenarios[n_late_avoidable], "#,0" )')
    # ghi chú ngắn cho bảng kiểm tra (bản đầy đủ ở cột note và docs/findings.md)
    add_calc_column("ana_commercial_checks", "Note short",
                    'SWITCH ( ana_commercial_checks[sort_order], '
                    '1, "Gross and discount match on every order", '
                    '2, "One checkout split by seller; too few to matter", '
                    '3, "Category GMV by item line; other metrics by main category", '
                    '4, "No commission data: GMV is not revenue", '
                    'ana_commercial_checks[note] )')
    add_calc_column("ana_campaign_month", "Day Type",
                    'IF ( ana_campaign_month[is_campaign], "Campaign day", "Normal day" )')
    add_calc_column("ana_campaign_late", "Day Type",
                    'IF ( ana_campaign_late[is_campaign], "Campaign day", "Normal day" )')
    add_calc_column("ana_seller_scorecard", "Seller Group",
                    'IF ( ana_seller_scorecard[is_slow_processing], "Slow processing (18)", "Normal (132)" )')
    add_calc_column("ana_sla_simulation", "Proposed SLA late rate",
                    'IF ( ana_sla_simulation[route_type] = "Intra-city", ana_sla_simulation[late_rate_if_sla_4d], '
                    'ana_sla_simulation[late_rate_current] )', "double", "0.0%")
    # bảng đối soát tiền: hiển thị theo tỷ VND. Power BI không hiểu dấu phẩy co giãn (#,0.0,,,) trong
    # formatString nên tạo cột "(bn)" = VND / 1e9; cột VND gốc giữ #,0
    for c in CASH_COLS:
        set_column_prop("ana_cash_reconciliation", c, "formatString: #,0", "formatString")
        add_calc_column("ana_cash_reconciliation", bn_col(c),
                        f"DIVIDE ( ana_cash_reconciliation[{c}], 1e9 )", "double", "#,0.0")
    write_measures_table()
    write_glossary_table()
    write_actions_table()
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

# ---- design tokens
W, H = 1280, 720
MARGIN, GAP = 24, 16
COL_W = (W - 2 * MARGIN - GAP) // 2          # 608: lưới 2 cột
X1, X2 = MARGIN, MARGIN + COL_W + GAP        # 24, 648
FULL_W = W - 2 * MARGIN                      # 1232
TOP = 88                                     # dưới tiêu đề + phụ đề
BOTTOM = 680                                 # trên footer
INK, MUTED, FAINT = "#1F2933", "#6B7280", "#9CA3AF"
BORDER, GRID = "#E5E7EB", "#EEF0F2"
PRIMARY, COMPARE, ISSUE = "#3B6E8F", "#B8C0C8", "#B45309"
# màu theo nghĩa: xanh/đỏ chỉ cho chỉ số có hướng tốt/xấu và có mốc so sánh; luôn kèm ▲▼ và chữ
GOOD, GOOD_BG, BAD, BAD_BG, WARN_BG = "#2E7D5B", "#E8F3ED", "#B4443A", "#FBECEA", "#FDF1E6"
GREY2 = "#8A949E"                            # xám thứ hai, phân biệt 2 series cùng là "so sánh"
FONT, FONT_SB = "Segoe UI", "Segoe UI Semibold"
FOOTER = "Synthetic simulated data — not real Shopee operations · Period 01/01–30/06/2026 · Snapshot 01/07/2026 00:00 · VND"
THEME_NAME = "ShopeeAnalytics"

THEME = {
    "name": THEME_NAME,
    "dataColors": [PRIMARY, COMPARE, ISSUE, "#7FA3BC", MUTED, "#D9DEE3", "#5B8DB0", "#E0A36B"],
    "background": "#FFFFFF", "foreground": INK, "tableAccent": PRIMARY,
    "good": GOOD, "bad": BAD, "neutral": MUTED, "maximum": BAD, "center": "#F3D9D6", "minimum": "#FFFFFF",
    "textClasses": {
        "title": {"fontFace": FONT_SB, "fontSize": 11, "color": INK},
        "header": {"fontFace": FONT_SB, "fontSize": 10, "color": INK},
        "label": {"fontFace": FONT, "fontSize": 10, "color": INK},
        "callout": {"fontFace": FONT_SB, "fontSize": 22, "color": INK},
    },
    "visualStyles": {
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": BORDER}}, "radius": 4}],
            "dropShadow": [{"show": False}],
            "title": [{"show": True, "fontFamily": FONT_SB, "fontSize": 11, "fontColor": {"solid": {"color": INK}}}],
            "valueAxis": [{"gridlineColor": {"solid": {"color": GRID}}, "labelColor": {"solid": {"color": MUTED}},
                           "fontSize": 9, "titleColor": {"solid": {"color": MUTED}}}],
            "categoryAxis": [{"gridlineColor": {"solid": {"color": GRID}}, "labelColor": {"solid": {"color": MUTED}},
                              "fontSize": 9, "titleColor": {"solid": {"color": MUTED}}}],
            "legend": [{"labelColor": {"solid": {"color": MUTED}}, "fontSize": 9}],
            "padding": [{"top": 8, "bottom": 8, "left": 10, "right": 10}],
        }},
        "page": {"*": {"background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                       "outspace": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}]}},
        "textbox": {"*": {"border": [{"show": False}], "background": [{"show": False}],
                          "padding": [{"top": 0, "bottom": 0, "left": 0, "right": 0}]}},
        "actionButton": {"*": {"border": [{"show": False}], "background": [{"show": False}],
                               "padding": [{"top": 0, "bottom": 0, "left": 0, "right": 0}]}},
    },
}


def lit(v) -> dict:
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def litL(v: int) -> dict:
    return {"expr": {"Literal": {"Value": f"{v}L"}}}


def solid(color: str) -> dict:
    return {"solid": {"color": lit(color)}}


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


def color_by(table: str, col: str, mapping: dict[str, str]) -> list[dict]:
    """dataPoint: màu theo giá trị của category/series."""
    return [{"properties": {"fill": solid(c)},
             "selector": {"data": [{"scopeId": {"Comparison": {
                 "ComparisonKind": 0, "Left": C(table, col),
                 "Right": {"Literal": {"Value": "'" + v + "'"}}}}}]}} for v, c in mapping.items()]


def color_measures(mapping: dict[str, str]) -> list[dict]:
    """dataPoint: màu cho từng series là measure/aggregation (selector metadata = queryRef)."""
    return [{"properties": {"fill": solid(c)}, "selector": {"metadata": q}} for q, c in mapping.items()]


NO_AXIS_TITLES = {"valueAxis": [{"properties": {"showAxisTitle": lit(False)}}],
                  "categoryAxis": [{"properties": {"showAxisTitle": lit(False)}}]}
NO_TOTALS = {"total": [{"properties": {"totals": lit(False)}}]}


def run(text: str, size: int = 10, color: str = INK, bold: bool = False, italic: bool = False) -> dict:
    st = {"fontFamily": FONT_SB if bold else FONT, "fontSize": f"{size}pt", "color": color}
    if italic:
        st["fontStyle"] = "italic"
    return {"value": text, "textStyle": st}


class Page:
    def __init__(self, name: str, display: str):
        self.name, self.display, self.visuals, self.z = name, display, [], 0

    def add(self, vid, x, y, w, h, visual: dict, filters: dict | None = None, how: str | None = None):
        assert x + w <= W and y + h <= H, f"{self.name}/{vid} nằm ngoài trang"
        self.z += 1
        vc = {"$schema": VC_SCHEMA, "name": f"{self.name}_{vid}",
              "position": {"x": x, "y": y, "z": self.z * 1000, "height": h, "width": w, "tabOrder": self.z * 1000},
              "visual": visual}
        if filters:
            vc["filterConfig"] = filters
        if how:
            vc["howCreated"] = how
        self.visuals.append(vc)

    def text(self, vid, x, y, w, h, paragraphs: list[list[dict]], boxed: bool = False):
        vis = {"visualType": "textbox",
               "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": r} for r in paragraphs]}}]},
               "drillFilterOtherVisuals": True}
        if boxed:   # khung giống card (theme tắt viền textbox mặc định)
            vis["visualContainerObjects"] = {
                "border": [{"properties": {"show": lit(True), "color": solid(BORDER), "radius": lit(4)}}],
                "padding": [{"properties": {"top": lit(14), "bottom": lit(14), "left": lit(16), "right": lit(16)}}]}
        self.add(vid, x, y, w, h, vis)

    def card(self, vid, x, y, w, h, measure: str, label: str, units: int | None = None, precision: int | None = None,
             size: int = 20):
        lab = {"fontSize": lit(size), "color": solid(INK), "fontFamily": lit(FONT_SB)}
        if units:
            lab["labelDisplayUnits"] = lit(units)
        if precision is not None:
            lab["labelPrecision"] = litL(precision)
        self.add(vid, x, y, w, h, {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [proj(M(measure), label)]}}},
            "objects": {"labels": [{"properties": lab}],
                        "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(9), "color": solid(MUTED)}}]},
            "drillFilterOtherVisuals": True})

    def card_delta(self, vid, x, y, w, h, text_measure: str, color_measure: str):
        """Dòng thay đổi dưới thẻ KPI: chữ + ▲▼ + better/worse, màu lấy từ measure (xanh tốt, đỏ xấu, xám ≈)."""
        self.add(vid, x, y, w, h, {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [proj(M(text_measure), "Change")]}}},
            "objects": {"labels": [{"properties": {"fontSize": lit(9), "fontFamily": lit(FONT_SB),
                                                   "color": {"solid": {"color": {"expr": M(color_measure)}}}}}],
                        "categoryLabels": [{"properties": {"show": lit(False)}}]},
            "visualContainerObjects": {"border": [{"properties": {"show": lit(False)}}],
                                       "background": [{"properties": {"show": lit(False)}}],
                                       "padding": [{"properties": {"top": lit(0), "bottom": lit(0),
                                                                   "left": lit(4), "right": lit(4)}}]},
            "drillFilterOtherVisuals": True})

    def chart(self, vid, x, y, w, h, vtype: str, roles: dict[str, list[dict]], title: str,
              sort: list[tuple[dict, str]] | None = None, filters: dict | None = None, objects: dict | None = None):
        q = {"queryState": {r: {"projections": ps} for r, ps in roles.items()}}
        if sort:
            q["sortDefinition"] = {"sort": [{"field": f, "direction": d} for f, d in sort], "isDefaultSort": False}
        vis = {"visualType": vtype, "query": q,
               "visualContainerObjects": {"title": [{"properties": {"show": lit(True), "text": lit(title),
                                                                    "titleWrap": lit(True)}}]},
               "drillFilterOtherVisuals": True}
        if objects:
            vis["objects"] = objects
        self.add(vid, x, y, w, h, vis, filters)

    def slicer(self, vid, x, y, w, h, field: dict, label: str, filters: dict | None = None):
        """Slicer dạng dropdown, chọn nhiều, áp cho cả trang (mặc định của slicer)."""
        self.add(vid, x, y, w, h, {
            "visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [proj(field, label)]}}},
            "objects": {"data": [{"properties": {"mode": lit("Dropdown")}}],
                        "selection": [{"properties": {"selectAllCheckboxEnabled": lit(True),
                                                      "singleSelect": lit(False)}}],
                        "header": [{"properties": {"show": lit(True), "textSize": lit(9), "fontColor": solid(MUTED),
                                                   "text": lit(label)}}],
                        "items": [{"properties": {"textSize": lit(9)}}]},
            "drillFilterOtherVisuals": True}, filters)

    def link(self, vid, x, y, w, h, label: str, target: str, size: int = 12, color: str = PRIMARY,
             align: str = "left"):
        """Nút điều hướng dạng link chữ: không nền, không viền."""
        self.add(vid, x, y, w, h, {
            "visualType": "actionButton",
            "objects": {
                "icon": [{"properties": {"shapeType": lit("blank")}, "selector": {"id": "default"}}],
                "text": [{"properties": {"show": lit(True)}},
                         {"properties": {"text": lit(label), "fontColor": solid(color), "fontSize": lit(size),
                                         "fontFamily": lit(FONT_SB), "horizontalAlignment": lit(align)},
                          "selector": {"id": "default"}}],
                "fill": [{"properties": {"show": lit(False)}}],
                "outline": [{"properties": {"show": lit(False)}}],
            },
            "visualContainerObjects": {"visualLink": [{"properties": {
                "show": lit(True), "type": lit("PageNavigation"), "navigationSection": lit(target)}}]},
            "drillFilterOtherVisuals": True}, how="InsertVisualButton")

    def chrome(self, title: str, subtitle: str):
        # tiêu đề và phụ đề tách 2 textbox, đủ chiều cao để không bị cắt chữ
        self.text("title", X1, 14, 1080, 36, [[run(title, 20, bold=True)]])
        self.text("subtitle", X1, 52, FULL_W, 26, [[run(subtitle, 10, MUTED)]])
        self.link("home", W - MARGIN - 120, 18, 120, 26, "← Contents", "p01_contents", size=9, color=MUTED,
                  align="right")
        self.footer()

    def footer(self):
        self.text("footer", X1, 694, FULL_W, 18, [[run(FOOTER, 8, FAINT, italic=True)]])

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


def tcol(col: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}


def where_filter(name: str, table: str, col: str, condition: dict, ftype: str = "Categorical") -> dict:
    return {"name": name, "field": C(table, col), "type": ftype, "filter": {
        "Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}], "Where": [{"Condition": condition}]}}


def in_filter(name: str, table: str, col: str, values: list[str]) -> dict:
    return {"filters": [where_filter(name, table, col, {"In": {
        "Expressions": [tcol(col)], "Values": [[{"Literal": {"Value": v}}] for v in values]}})]}


def date_range_filter(name: str, table: str, col: str, start: str, end_excl: str) -> dict:
    def cmp(kind: int, d: str) -> dict:
        return {"Comparison": {"ComparisonKind": kind, "Left": tcol(col),
                               "Right": {"Literal": {"Value": f"datetime'{d}T00:00:00'"}}}}
    return {"filters": [where_filter(name, table, col, {"And": {"Left": cmp(2, start), "Right": cmp(3, end_excl)}},
                                     "Advanced")]}


CARRIER_COLORS = {"Carrier B": BAD, "Carrier A": COMPARE, "SPX": GREY2}   # chỉ Carrier_B là vấn đề
SELLER_COLORS = {"Slow processing (18)": BAD, "Normal (132)": COMPARE}


def page_contents() -> Page:
    p = Page("p01_contents", "Contents")
    p.text("title", X1, 24, FULL_W, 40, [[run("Shopee Seller Performance & Fulfillment — H1 2026", 22, bold=True)]])
    p.text("subtitle", X1, 68, FULL_W, 26, [[run(
        "Late deliveries, sellers, carriers, campaigns and cash, for Head of Operations, Seller Management and Commercial.",
        11, MUTED)]])
    hw = (FULL_W - 2 * GAP) // 3
    heads = [("73%", "of late orders avoided by two changes: move Carrier_B off routes to Binh Duong/Can Tho, "
                     "and set the intra-city delivery promise to 4 days."),
             ("10.6% → 6.1%", "overall late rate if the intra-city promise moves from 3 to 4 days. Intra- and "
                              "inter-city transit are the same (median ~50h)."),
             ("93%", "of Carrier_B orders to Binh Duong/Can Tho delivered late since 01/04, up from 6–7% before.")]
    for i, (num, cap) in enumerate(heads):
        p.text(f"head{i+1}", X1 + i * (hw + GAP), 116, hw, 170,
               [[run(num, 34, ISSUE, bold=True)], [run(cap, 11, INK)]], boxed=True)
    p.text("pages_hdr", X1, 314, FULL_W, 28, [[run("Pages", 13, bold=True)]])
    nav = [("p02_exec", "Executive overview", "KPIs, root causes of late orders, and the changes that avoid most of them."),
           ("p03_fulfillment", "Fulfillment", "Late rate by week and carrier, origin × destination heatmap, SLA scenarios."),
           ("p04_seller", "Seller", "Volume vs late rate for every seller, and the 10 sellers to act on."),
           ("p05_campaign_cash", "Campaign & cash", "Campaign vs normal days within the same month; GMV to cash reconciliation."),
           ("p055_commercial", "Commercial & customer", "Category mix, campaign discount and shipping subsidy, orders per customer, rating within segments."),
           ("p07_action", "Action", "Five actions with owner, baseline, measurement window and guardrail."),
           ("p06_glossary", "Glossary", "Definition and scope of every metric; limitations.")]
    for i, (target, label, desc) in enumerate(nav):
        y = 348 + i * 46
        p.link(f"nav{i+1}", X1, y, 260, 38, label + " →", target, size=12)
        p.text(f"desc{i+1}", X1 + 280, y + 9, FULL_W - 280, 26, [[run(desc, 11, MUTED)]])
    p.footer()
    return p


def page_exec() -> Page:
    p = Page("p02_exec", "Executive overview")
    p.chrome("Executive overview",
             "Whole period. On-time by delivery date, other KPIs by order date. Change line: Apr–Jun vs Jan–Mar "
             "(no targets in the data).")
    big = 272
    cw = (FULL_W - big - 5 * GAP) // 5
    hc, hd = 78, 20   # thẻ: số + nhãn; dòng delta nằm dưới, không đè nhãn
    cards = [("On-time Delivery Rate", "On-time delivery", None, None, 26),
             ("Orders Placed", "Orders placed", None, 0, 20), ("Delivered GMV", "Delivered GMV (VND)", None, 2, 20),
             ("Delivered AOV", "Delivered AOV (VND)", 1000000, 2, 20), ("Cancellation Rate", "Cancellation rate", None, None, 20),
             ("30-day Repeat Rate", "30-day repeat", None, None, 20)]
    x = X1
    for i, (m, lbl, units, prec, size) in enumerate(cards):
        w = big if i == 0 else cw
        p.card(f"card{i+1}", x, TOP, w, hc, m, lbl, units, prec, size)
        p.card_delta(f"delta{i+1}", x, TOP + hc, w, hd, f"{m} vs Jan-Mar", f"{m} vs Jan-Mar color")
        x += w + GAP
    r2, h2 = TOP + hc + hd + GAP, 248
    p.text("headlines", X1, r2, COL_W, h2, [
        [run("73%", 24, INK, bold=True)],
        [run("of 5,041 late orders avoided by two changes: Carrier_B off Binh Duong/Can Tho, intra-city promise 4 days.", 10)],
        [run("10.6% → 6.1%", 24, INK, bold=True)],
        [run("overall late rate with a 4-day intra-city promise; intra- and inter-city transit are the same (~50h).", 10)],
        [run("1 Apr", 24, BAD, bold=True)],
        [run("Carrier_B to BD/CT (93% late, was 6–7%) and 18 sellers (hand-over ~13h → ~58h) broke on the same day.", 10)],
    ], boxed=True)
    p.chart("rootcause", X2, r2, COL_W, h2, "clusteredBarChart",
            {"Category": [proj(C("ana_late_root_cause", "Cause"), "Cause")],
             "Y": [proj(M("Late Orders (root cause)"), "Late orders")],
             "Tooltips": [proj(M("Share of Late Orders"), "Share of late orders")]},
            "Intra-city SLA and Carrier_B → BD/CT account for 73% of 5,041 late orders",
            sort=[(C("ana_late_root_cause", "Cause"), "Ascending")],
            filters=in_filter("causes", "ana_late_root_cause", "root_cause_code", ["'a'", "'b'", "'c'", "'d'"]),
            objects={"dataPoint": [{"properties": {"fill": solid(BAD)}}],
                     "labels": [{"properties": {"show": lit(True), "color": solid(INK), "fontSize": lit(9)}}],
                     "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "maxMarginFactor": lit(45)}}],
                     "valueAxis": [{"properties": {"show": lit(False), "showAxisTitle": lit(False)}}]})
    r3 = r2 + h2 + GAP
    h3 = BOTTOM - r3
    p.chart("trend", X1, r3, COL_W, h3, "clusteredColumnChart",
            {"Category": [proj(C("dim_date", "Month"), "Order month")],
             "Y": [proj(M("Orders Placed"), "Orders placed")]},
            "Orders +18% Jan→Jun while delivered AOV stays flat at ~3.55–3.59M VND: growth comes from volume",
            sort=[(C("dim_date", "Month"), "Ascending")],
            filters=in_filter("inperiod", "dim_date", "is_in_period", ["true"]),
            objects={**NO_AXIS_TITLES, "dataPoint": [{"properties": {"fill": solid(PRIMARY)}}],
                     "labels": [{"properties": {"show": lit(True), "fontSize": lit(9)}}]})
    p.chart("scenarios", X2, r3, COL_W, h3, "clusteredBarChart",
            {"Category": [proj(C("ana_q9_scenarios", "Scenario label"), "Scenario")],
             "Y": [proj(A("ana_q9_scenarios", "pct_of_late", 4), "% of 5,041 late orders")]},
            "Scenario B avoids 3.4× more late orders than 10 sellers + 3 routes: 73% vs 21%",
            sort=[(C("ana_q9_scenarios", "Scenario label"), "Ascending")],
            filters=in_filter("total", "ana_q9_scenarios", "component", ["'= Total'"]),
            objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": M("Scenario Color")}}}},
                                    "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}],
                     "labels": [{"properties": {"show": lit(True), "color": solid(INK), "fontSize": lit(10)}}],
                     "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "maxMarginFactor": lit(50)}}],
                     "valueAxis": [{"properties": {"show": lit(False), "showAxisTitle": lit(False)}}]})
    return p


def page_fulfillment() -> Page:
    p = Page("p03_fulfillment", "Fulfillment")
    p.chrome("Fulfillment",
             "Late rate by order week and by route counts overdue backlog (in transit past its promise at snapshot) as late.")
    # slicer áp cả trang: lọc weekly, heatmap, bảng carrier; không lọc SLA và top routes (số cả kỳ)
    hs = 48
    p.slicer("sl_month", X1, TOP, 200, hs, C("dim_date", "Month"), "Order month",
             filters=in_filter("inperiod", "dim_date", "is_in_period", ["true"]))
    p.slicer("sl_carrier", X1 + 200 + GAP, TOP, 200, hs, C("dim_carrier", "Carrier display"), "Carrier")
    p.text("sl_note", X1 + 2 * (200 + GAP), TOP + 6, FULL_W - 2 * (200 + GAP), hs - 6, [
        [run("Slicers filter the weekly trend, the heatmap and the carrier table (order month, late incl. overdue backlog). "
             "The SLA scenario and the top routes are whole-period results and do not change.", 9, MUTED)]])
    t1 = TOP + hs + 12
    h1 = 236
    p.chart("weekly", X1, t1, COL_W, h1, "lineChart",
            {"Category": [proj(C("ana_carrier_weekly", "order_week"), "Order week")],
             "Series": [proj(C("dim_carrier", "Carrier display"), "Carrier")],
             "Y": [proj(M("Weekly Late Rate"), "Late rate")]},
            "Carrier_B jumps from ~4% to 34–42% late in the week of 30/03; A and SPX stay near 5–10%",
            sort=[(C("ana_carrier_weekly", "order_week"), "Ascending")],
            filters=date_range_filter("fullweeks", "ana_carrier_weekly", "order_week", "2026-01-05", "2026-06-29"),
            objects={**NO_AXIS_TITLES, "dataPoint": color_by("dim_carrier", "Carrier display", CARRIER_COLORS),
                     # nhãn cuối đường của SPX bị ẩn khi chồng Carrier A: bật legend để đủ 3 carrier
                     "legend": [{"properties": {"show": lit(True), "position": lit("TopRight"),
                                                "showTitle": lit(False), "fontSize": lit(9)}}],
                     "seriesLabels": [{"properties": {"show": lit(True), "fontSize": lit(9)}}],
                     "lineStyles": [{"properties": {"strokeWidth": lit(3)},
                                     "selector": {"data": [{"scopeId": {"Comparison": {
                                         "ComparisonKind": 0, "Left": C("dim_carrier", "Carrier display"),
                                         "Right": {"Literal": {"Value": "'Carrier B'"}}}}}]}}],
                     "xAxisReferenceLine": [{"properties": {
                         "show": lit(True), "displayName": lit("Carrier_B break, 1 Apr"),
                         "value": {"expr": {"Literal": {"Value": "datetime'2026-03-30T00:00:00'"}}},
                         "lineColor": solid(BAD), "style": lit("dashed"), "transparency": lit(0),
                         "dataLabelShow": lit(True), "dataLabelColor": solid(BAD), "dataLabelText": lit("Name"),
                         "dataLabelHorizontalPosition": lit("right"), "dataLabelVerticalPosition": lit("above")},
                         "selector": {"id": "1"}}]})
    fill_rule = {"FillRule": {"Input": M("Route Late Rate"), "FillRule": {"linearGradient2": {
        "min": {"color": {"Literal": {"Value": "'#FFFFFF'"}}},
        "max": {"color": {"Literal": {"Value": f"'{BAD}'"}}},
        "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}
    p.chart("heatmap", X2, t1, COL_W, h1, "pivotTable",
            {"Rows": [proj(C("ana_carrier_route_month", "origin_city"), "Origin")],
             "Columns": [proj(C("ana_carrier_route_month", "delivery_city"), "Destination")],
             "Values": [proj(M("Route Late Rate"), "Late rate")]},
            "Hot spots: the intra-city diagonal and deliveries to Binh Duong / Can Tho",
            objects={"values": [{"properties": {"backColor": {"solid": {"color": {"expr": fill_rule}}}},
                                 "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                                              "metadata": "_Measures.Route Late Rate"}},
                                {"properties": {"fontSize": lit(9)}}],
                     "columnHeaders": [{"properties": {"wordWrap": lit(True), "fontSize": lit(9)}}],
                     "rowHeaders": [{"properties": {"fontSize": lit(9)}}],
                     "columnWidth": [{"properties": {"value": lit(76)},
                                      "selector": {"metadata": "_Measures.Route Late Rate"}}],
                     "subTotals": [{"properties": {"rowSubtotals": lit(False), "columnSubtotals": lit(False)}}]})
    r2 = t1 + h1 + GAP
    h2 = BOTTOM - r2
    w3 = (FULL_W - 2 * GAP) // 3
    xs = [X1 + i * (w3 + GAP) for i in range(3)]
    sla_colors = {qref(A("ana_sla_simulation", "late_rate_current", 1)): BAD,
                  qref(A("ana_sla_simulation", "Proposed SLA late rate", 1)): GOOD}
    p.chart("sla", xs[0], r2, w3, h2, "clusteredColumnChart",
            {"Category": [proj(C("ana_sla_simulation", "route_type"), "Route type")],
             "Y": [proj(A("ana_sla_simulation", "late_rate_current", 1), "Current promise (3d intra / 5d inter)"),
                   proj(A("ana_sla_simulation", "Proposed SLA late rate", 1), "Proposed (intra-city 4d)")]},
            "Same transit, different promise: intra-city late 37.5% → 9.6% with a 4-day promise (excl. Carrier_B → BD/CT)",
            objects={**NO_AXIS_TITLES, "dataPoint": color_measures(sla_colors),
                     "labels": [{"properties": {"show": lit(True), "fontSize": lit(9)}}]})
    # tổng độ rộng cột ≤ ~340 trong khung 400 để không có thanh cuộn ngang
    car_cols = [(C("dim_carrier", "Carrier display"), "Carrier", 70), (M("Late Rate (order cohort)"), "Late rate", 52),
                (M("Transit P50 (h)"), "Transit P50 (h)", 54), (M("Transit P90 (h)"), "Transit P90 (h)", 54),
                (M("Processing P90 (h)"), "P90 proc. (h)", 54), (M("Overdue Backlog"), "Overdue", 56)]
    p.chart("carriers", xs[1], r2, w3, h2, "tableEx", {"Values": [proj(f, l) for f, l, _ in car_cols]},
            "Carrier_B: transit P90 139h vs ~73h, 48 of 56 overdue orders",
            objects={"values": [{"properties": {"fontSize": lit(9)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}],
                     "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": qref(f)}}
                                     for f, _, w in car_cols]})
    rt_cols = [(C("ana_route_scorecard", "route"), "Route", 140), (C("ana_route_scorecard", "late_rate"), "Late rate", 52),
               (A("ana_route_scorecard", "n_carrier_avoidable"), "Carrier-avoid.", 70),
               (C("ana_route_scorecard", "Main carrier display"), "Main carrier", 80)]
    p.chart("routes", xs[2], r2, w3, h2, "tableEx", {"Values": [proj(f, l) for f, l, _ in rt_cols]},
            "Top 3 routes by carrier-avoidable late orders: all Carrier_B into BD/CT (whole period)",
            sort=[(A("ana_route_scorecard", "n_carrier_avoidable"), "Descending")],
            filters=in_filter("sel", "ana_route_scorecard", "is_selected", ["true"]),
            objects={**NO_TOTALS, "values": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}],
                     "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": qref(f)}}
                                     for f, _, w in rt_cols]})
    return p


def page_seller() -> Page:
    p = Page("p04_seller", "Seller")
    p.chrome("Seller", "All 150 sellers have ≥ 269 delivered orders (minimum sample 200), so no seller is ranked on a handful of orders.")
    h1 = 266
    p.chart("scatter_vol", X1, TOP, COL_W, h1, "scatterChart",
            {"Category": [proj(C("ana_seller_scorecard", "Seller display"), "Seller")],
             "Series": [proj(C("ana_seller_scorecard", "Seller Group"), "Seller group")],
             "X": [proj(A("ana_seller_scorecard", "n_delivered"), "Delivered orders")],
             "Y": [proj(A("ana_seller_scorecard", "late_rate", 1), "Late rate")]},
            "18 slow sellers run 24–30% late at the same volume as everyone else (8.7%); all of it from April",
            objects={"dataPoint": color_by("ana_seller_scorecard", "Seller Group", SELLER_COLORS)})
    p.chart("scatter_proc", X2, TOP, COL_W, h1, "scatterChart",
            {"Category": [proj(C("ana_seller_scorecard", "Seller display"), "Seller")],
             "Series": [proj(C("ana_seller_scorecard", "Seller Group"), "Seller group")],
             "X": [proj(A("ana_seller_scorecard", "processing_p50_h", 1), "Processing P50 (h)")],
             "Y": [proj(A("ana_seller_scorecard", "late_rate", 1), "Late rate")]},
            "18 sellers went from ~13h to ~58h median processing on 1 Apr; whole-period medians 19.5–39.7h",
            objects={"dataPoint": color_by("ana_seller_scorecard", "Seller Group", SELLER_COLORS)})
    r2 = TOP + h1 + GAP
    wt = 820
    top_cols = [("priority_rank", "Rank", 44, False), ("Seller display", "Seller", 80, False),
                ("n_delivered", "Delivered", 70, True), ("late_rate", "Late rate", 64, False),
                ("late_rate_ci_low", "CI low (95%)", 70, False), ("late_rate_jan_mar", "Late Jan–Mar", 74, False),
                ("late_rate_apr_jun", "Late Apr–Jun", 74, False), ("processing_p50_h", "Processing P50 (h)", 84, False),
                ("n_seller_avoidable", "Seller-avoidable late", 90, True), ("avg_rating", "Avg rating", 60, False)]
    top_proj = [proj(A("ana_seller_scorecard", c) if agg else C("ana_seller_scorecard", c), lbl)
                for c, lbl, _, agg in top_cols]
    p.chart("top10", X1, r2, wt, BOTTOM - r2, "tableEx", {"Values": top_proj},
            "10 sellers to act on: 3–9% late in Jan–Mar, 44–53% in Apr–Jun, when their processing jumped",
            sort=[(C("ana_seller_scorecard", "priority_rank"), "Ascending")],
            filters=in_filter("selected", "ana_seller_scorecard", "is_selected", ["true"]),
            objects={"values": [{"properties": {"fontSize": lit(9)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}],
                     "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": pr["queryRef"]}}
                                     for (_, _, w, _), pr in zip(top_cols, top_proj)]})
    xm, wm = X1 + wt + GAP, FULL_W - wt - GAP
    hm = 176
    p.chart("tier", xm, r2, wm, hm, "pivotTable",
            {"Rows": [proj(C("ana_seller_month", "seller_tier"), "Seller tier")],
             "Columns": [proj(C("ana_seller_month", "fulfillment_model"), "Fulfillment")],
             "Values": [proj(M("Seller Late Rate"), "Late rate")]},
            "Tier and fulfillment model do not explain late delivery: 10.5–10.8% by tier, 10.6% in both models",
            objects={"values": [{"properties": {"fontSize": lit(9)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}],
                     "rowHeaders": [{"properties": {"fontSize": lit(9)}}]})
    p.text("tier_note", xm, r2 + hm + GAP, wm, BOTTOM - r2 - hm - GAP, [
        [run("Why cells differ", 10, bold=True)],
        [run("Gaps between cells (8.9–12.4%) follow the share of the 18 slow sellers. Without them every cell is "
             "8.3–9.6%.", 9, MUTED)]], boxed=True)
    return p


def page_campaign_cash() -> Page:
    p = Page("p05_campaign_cash", "Campaign & cash")
    p.chrome("Campaign & cash", "Campaign = 6 shopping events (1.1 to 6.6), 3 days each. Campaign vs normal days compared within the same month.")
    h1 = 226
    p.chart("opd", X1, TOP, COL_W, h1, "clusteredColumnChart",
            {"Category": [proj(C("ana_campaign_month", "Month"), "Order month")],
             "Series": [proj(C("ana_campaign_month", "Day Type"), "Day type")],
             "Y": [proj(M("Campaign Orders per Day"), "Orders per day")]},
            "Campaign days bring 2.9× the orders per day, in every month",
            sort=[(C("ana_campaign_month", "Month"), "Ascending")],
            objects={**NO_AXIS_TITLES,
                     "dataPoint": color_by("ana_campaign_month", "Day Type",
                                           {"Campaign day": ISSUE, "Normal day": COMPARE})})
    p.chart("late", X2, TOP, COL_W, h1, "clusteredColumnChart",
            {"Category": [proj(C("ana_campaign_late", "Carrier display"), "Carrier")],
             "Series": [proj(C("ana_campaign_late", "Day Type"), "Day type")],
             "Y": [proj(M("Campaign Late Rate"), "Late rate")]},
            "Within each carrier, campaign days are 2.3–2.8× later (excludes Carrier_B → Binh Duong/Can Tho from 01/04)",
            objects={**NO_AXIS_TITLES,
                     "dataPoint": color_by("ana_campaign_late", "Day Type", {"Campaign day": ISSUE, "Normal day": COMPARE}),
                     "labels": [{"properties": {"show": lit(True), "fontSize": lit(9)}}]})
    r2, h2 = TOP + h1 + GAP, 144
    p.chart("cancel", X1, r2, COL_W, h2, "clusteredColumnChart",
            {"Category": [proj(C("ana_campaign_month", "Month"), "Order month")],
             "Series": [proj(C("ana_campaign_month", "Day Type"), "Day type")],
             "Y": [proj(M("Campaign Cancellation Rate"), "Cancellation rate")]},
            "Cancellation is higher on campaign days in every month: 6.3% vs 4.3%",
            sort=[(C("ana_campaign_month", "Month"), "Ascending")],
            objects={**NO_AXIS_TITLES,
                     "dataPoint": color_by("ana_campaign_month", "Day Type", {"Campaign day": ISSUE, "Normal day": COMPARE})})
    p.card("gap", X2, r2, 240, h2, "Shipping Funding Gap", "Shipping funding gap (VND)", None, 2)
    p.text("gap_note", X2 + 240 + GAP, r2, COL_W - 240 - GAP, h2, [
        [run("Shipping cost > fee collected", 11, bold=True)],
        [run("Shipping cost exceeded the fee collected (net of subsidy) by 342M VND on handed-over orders; 250M of it "
             "on the 18 campaign days, close to the 237M shipping subsidy. Shipping only, not company profit.", 10, MUTED)]],
        boxed=True)
    r3 = r2 + h2 + GAP
    p.chart("recon", X1, r3, FULL_W, 662 - r3, "tableEx",
            {"Values": [proj(C("ana_cash_reconciliation", "order_status"), "Order status"),
                        proj(A("ana_cash_reconciliation", "n_orders"), "Orders"),
                        proj(A("ana_cash_reconciliation", "gross_merchandise (bn)"), "Gross merchandise"),
                        proj(A("ana_cash_reconciliation", "item_discount (bn)"), "Item discount"),
                        proj(A("ana_cash_reconciliation", "net_merchandise (bn)"), "Net merchandise"),
                        proj(A("ana_cash_reconciliation", "customer_due (bn)"), "Customer due"),
                        proj(A("ana_cash_reconciliation", "charge_success (bn)"), "Charged (success)"),
                        proj(A("ana_cash_reconciliation", "refund_cancelled (bn)"), "Refund: cancelled"),
                        proj(A("ana_cash_reconciliation", "refund_partial_return (bn)"), "Refund: return"),
                        proj(A("ana_cash_reconciliation", "net_captured (bn)"), "Net captured"),
                        proj(A("ana_cash_reconciliation", "not_collected (bn)"), "Not collected")]},
            "Net captured cash 168.8bn = 176.0bn charged − 7.2bn refunded (bn VND)",
            objects={"values": [{"properties": {"fontSize": lit(9)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}]})
    p.text("recon_note", X1, 666, FULL_W, 22, [[run(
        "Cancelled orders owe nothing: every charged cancelled order was refunded in full. Not collected = COD still to be "
        "paid on open orders. Failed and pending charges are excluded.", 9, MUTED)]])
    return p


def page_commercial() -> Page:
    p = Page("p055_commercial", "Commercial & customer")
    p.chrome("Commercial & customer",
             "Category mix, campaign promotion and customers. GMV and cash are not platform revenue: there is no commission data.")
    h1 = 262
    cat_cols = [(C("ana_category_mix", "category"), "Category", 96), (A("ana_category_mix", "n_orders"), "Orders", 70),
                (C("ana_category_mix", "share_item_gmv"), "Share of GMV", 84),
                (C("ana_category_mix", "late_rate"), "Late rate", 70),
                (C("ana_category_mix", "cancellation_rate"), "Cancellation", 84),
                (C("ana_category_mix", "avg_rating"), "Avg rating", 70)]
    p.chart("category", X1, TOP, COL_W, h1, "tableEx", {"Values": [proj(f, l) for f, l, _ in cat_cols]},
            "Category does not drive lateness: each has 19–22% of GMV, late 10.2–11.3%, rating 4.24–4.27",
            sort=[(A("ana_category_mix", "n_orders"), "Descending")],
            objects={**NO_TOTALS, "values": [{"properties": {"fontSize": lit(9)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}],
                     "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": qref(f)}}
                                     for f, _, w in cat_cols]})
    promo_cols = [(C("ana_campaign_promo", "campaign"), "Campaign", 130),
                  (C("ana_campaign_promo", "orders_per_day"), "Orders per day", 70),
                  (C("ana_campaign_promo", "discount_rate"), "Item discount", 70),
                  (C("ana_campaign_promo", "subsidy_per_order_vnd"), "Subsidy per order (VND)", 96),
                  (C("ana_campaign_promo", "subsidy_share_of_fee"), "Subsidy / shipping fee", 80),
                  (C("ana_campaign_promo", "cancellation_rate"), "Cancellation", 76)]
    p.chart("promo", X2, TOP, COL_W, h1, "tableEx", {"Values": [proj(f, l) for f, l, _ in promo_cols]},
            "Every campaign: 8% discount and ~19.7k VND shipping subsidy per order (66% of the fee); normal days 1.5%, none",
            sort=[(C("ana_campaign_promo", "campaign"), "Ascending")],
            objects={**NO_TOTALS, "values": [{"properties": {"fontSize": lit(9)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}],
                     "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": qref(f)}}
                                     for f, _, w in promo_cols]})
    r2 = TOP + h1 + GAP
    h2 = BOTTOM - r2
    w3 = (FULL_W - 2 * GAP) // 3
    xs = [X1 + i * (w3 + GAP) for i in range(3)]
    p.chart("customers", xs[0], r2, w3, h2, "clusteredColumnChart",
            {"Category": [proj(C("ana_customer_orders", "orders_per_customer"), "Orders per customer")],
             "Y": [proj(A("ana_customer_orders", "n_customers"), "Customers")],
             "Tooltips": [proj(A("ana_customer_orders", "share_orders"), "Share of orders")]},
            "24% of customers place 6+ orders and make 61% of all orders",
            sort=[(C("ana_customer_orders", "orders_per_customer"), "Ascending")],
            objects={**NO_AXIS_TITLES, "dataPoint": [{"properties": {"fill": solid(PRIMARY)}}],
                     "labels": [{"properties": {"show": lit(True), "fontSize": lit(9)}}]})
    rat_cols = [(C("ana_rating_confounding", "segment_label"), "Within", 170),
                (C("ana_rating_confounding", "avg_rating_on_time"), "On time", 60),
                (C("ana_rating_confounding", "avg_rating_late"), "Late", 56),
                (C("ana_rating_confounding", "rating_gap"), "Gap", 50)]
    p.chart("rating", xs[1], r2, w3, h2, "tableEx", {"Values": [proj(f, l) for f, l, _ in rat_cols]},
            "Late orders score 1.4–1.8★ lower inside every category, seller group and route type",
            sort=[(C("ana_rating_confounding", "segment_label"), "Ascending")],
            objects={**NO_TOTALS, "values": [{"properties": {"fontSize": lit(9)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}],
                     "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": qref(f)}}
                                     for f, _, w in rat_cols]})
    chk_cols = [(C("ana_commercial_checks", "check_name"), "Check", 104),
                (C("ana_commercial_checks", "result"), "Result", 118),
                (C("ana_commercial_checks", "Note short"), "Note", 130)]
    p.chart("checks", xs[2], r2, w3, h2, "tableEx", {"Values": [proj(f, l) for f, l, _ in chk_cols]},
            "Σ items = Σ orders to the VND; only 1 same-minute basket in 50,000 orders",
            sort=[(C("ana_commercial_checks", "check_name"), "Ascending")],
            objects={**NO_TOTALS, "values": [{"properties": {"fontSize": lit(8), "wordWrap": lit(True)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9), "wordWrap": lit(True)}}],
                     "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": qref(f)}}
                                     for f, _, w in chk_cols]})
    return p


def page_action() -> Page:
    p = Page("p07_action", "Action")
    p.chrome("Action", "Five actions ranked by late orders avoided. Each has an owner, a baseline, a measurement window and a guardrail.")
    widths = {"Priority": 60, "Issue (evidence)": 270, "Action": 240, "Owner": 130, "Baseline": 150,
              "Measure and window": 170, "Guardrail": 170}
    ha = 360
    p.chart("actions", X1, TOP, FULL_W, ha, "tableEx",
            {"Values": [proj(C("Actions", c), c) for c in widths]},
            "Act on Carrier_B and the intra-city promise first: together they avoid 73% of late orders",
            sort=[(C("Actions", "Priority"), "Ascending")],
            objects={"values": [{"properties": {"wordWrap": lit(True), "fontSize": lit(10)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(10), "wordWrap": lit(True)}}],
                     "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": f"Actions.{c}"}}
                                     for c, w in widths.items()],
                     **NO_TOTALS})
    p.text("evidence", X1, TOP + ha + GAP, FULL_W, BOTTOM - TOP - ha - GAP, [
        [run("Evidence vs hypothesis", 11, bold=True)],
        [run("Evidence: the late-rate jumps, transit times and processing gaps above are measured in the data. "
             "Hypotheses to test: why Carrier_B broke on 01/04, and whether a longer promise costs conversion "
             "(no funnel data). Data to add: cancel reason and actor, carrier incident log, checkout funnel.", 10)],
    ], boxed=True)
    return p


def page_glossary() -> Page:
    p = Page("p06_glossary", "Glossary")
    p.chrome("Glossary", "Definition, numerator / denominator and scope of every metric in this report.")
    widths = {"Area": 110, "Metric": 190, "Definition": 560, "Scope": 330}
    hg = 452
    p.chart("glossary", X1, TOP, FULL_W, hg, "tableEx",
            {"Values": [proj(C("Glossary", "Area"), "Area"), proj(C("Glossary", "Metric"), "Metric"),
                        proj(C("Glossary", "Definition"), "Definition"), proj(C("Glossary", "Scope"), "Scope / filter")]},
            "Metric definitions",
            sort=[(C("Glossary", "Area"), "Ascending"), (C("Glossary", "Metric"), "Ascending")],
            objects={"values": [{"properties": {"wordWrap": lit(True), "fontSize": lit(9)}}],
                     "columnHeaders": [{"properties": {"fontSize": lit(9)}}],
                     "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": f"Glossary.{c}"}}
                                     for c, w in widths.items()],
                     **NO_TOTALS})
    p.text("limits", X1, TOP + hg + GAP, FULL_W, BOTTOM - TOP - hg - GAP, [
        [run("Limitations", 11, bold=True)],
        [run("• Synthetic data. In the root-cause split the residual group 'Other' is 0, because the simulator generated "
             "late orders from exactly these mechanisms. Real data would leave a residual, and the priority order would change the split.", 9)],
        [run("• Correlation ≠ causation (e.g., late delivery vs rating). The conversion cost of a longer SLA cannot be measured "
             "(no funnel data). No commission, inventory or acquisition cost data.", 9)],
        [run("• June is not mature (713 open orders at snapshot); 30-day repeat excludes customers without 30 days of observation.", 9)],
    ], boxed=True)
    return p


def write_theme() -> None:
    tdir = RPT.parent / "StaticResources" / "RegisteredResources"
    tdir.mkdir(parents=True, exist_ok=True)
    for old in tdir.glob("*.json"):          # bản Desktop tự đổi tên khi import theme bằng tay
        old.unlink()
    (tdir / f"{THEME_NAME}.json").write_text(json.dumps(THEME, indent=2), encoding="utf-8")
    # ở theme bản cài đặt, Desktop ghi đầy đủ phần tên file (kèm .json); thiếu thì lần lưu sau nó gỡ theme
    (RPT.parent.parent / "theme").mkdir(exist_ok=True)
    (RPT.parent.parent / "theme" / f"{THEME_NAME}.json").write_text(json.dumps(THEME, indent=2), encoding="utf-8")
    rj = RPT / "report.json"
    r = json.loads(rj.read_text(encoding="utf-8"))
    base = r["themeCollection"]["baseTheme"]
    r["themeCollection"]["customTheme"] = {"name": f"{THEME_NAME}.json", "reportVersionAtImport": base["reportVersionAtImport"],
                                           "type": "RegisteredResources"}
    pk = [x for x in r.get("resourcePackages", []) if x["name"] != "RegisteredResources"]
    pk.append({"name": "RegisteredResources", "type": "RegisteredResources",
               "items": [{"name": f"{THEME_NAME}.json", "path": f"{THEME_NAME}.json", "type": "CustomTheme"}]})
    r["resourcePackages"] = pk
    rj.write_text(json.dumps(r, indent=2), encoding="utf-8")
    print(f"[report] custom theme {THEME_NAME}")


def build_report() -> None:
    write_theme()
    pages_dir = RPT / "pages"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    pages_dir.mkdir(parents=True)
    pages = [page_contents(), page_exec(), page_fulfillment(), page_seller(), page_campaign_cash(), page_commercial(),
             page_action(), page_glossary()]
    for p in pages:
        p.write(pages_dir)
    (pages_dir / "pages.json").write_text(json.dumps({
        "$schema": PAGES_SCHEMA, "pageOrder": [p.name for p in pages], "activePageName": pages[0].name},
        indent=2), encoding="utf-8")
    text = json.dumps([v for p in pages for v in p.visuals], ensure_ascii=False)
    shown = re.sub(r'"(name|queryRef|nativeQueryRef|Entity|Property|metadata|navigationSection)": "[^"]*"', "", text)
    assert not re.search(r"\bQ[1-9]\b|\bbrief\b", shown, re.I), "Còn tiền tố Q.. hoặc nhắc tới brief"
    print(f"[report] {len(pages)} pages, {sum(len(p.visuals) for p in pages)} visuals")


if __name__ == "__main__":
    build_model()
    build_report()
