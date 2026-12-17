"""
01_load_raw.py
Nạp 9 file CSV Shopee từ data_raw/ lên BigQuery (dataset Dan_Shopee_raw).

- Đọc mọi cột dạng chuỗi -> DỊCH giá trị tiếng Việt sang tiếng Anh theo mappings/value_mapping.csv
  -> kiểm chứng không đổi data (sai là dừng) -> ép kiểu theo data dictionary (định dạng chặt, sai là dừng).
- Sau bước này toàn bộ data là tiếng Anh (kể cả reviews.comment).
- Khai báo schema tường minh (không autodetect); timestamp là giờ VN -> DATETIME.
- WRITE_TRUNCATE: chạy lại bao nhiêu lần cũng ra cùng kết quả.
- Đối chiếu số dòng sau khi load.

Chạy thử (không upload):  python python/01_load_raw.py --dry-run
Chạy thật:                 python python/01_load_raw.py
"""
import sys
from pathlib import Path

import pandas as pd

# ===== CẤU HÌNH =====
BASE = Path(__file__).resolve().parent.parent          # thư mục shopee-project
DATA_DIR = BASE / "data_raw"
KEY_PATH = BASE / "key" / "jda-k1-2afad6d8f47e.json"
MAPPING_PATH = BASE / "mappings" / "value_mapping.csv"
PROJECT_ID = "jda-k1"
DATASET_ID = "Dan_Shopee_raw"

# Khóa an toàn: project chung của lớp, chỉ cho ghi vào dataset của mình
assert DATASET_ID.startswith("Dan_"), "Sai dataset - dừng để tránh ghi đè bảng người khác"

# ===== SCHEMA THEO DATA DICTIONARY =====
S, I, F, D, T = "STRING", "INT64", "FLOAT64", "DATE", "DATETIME"
SCHEMAS = {
    "campaigns": {"campaign_id": S, "campaign_name": S, "start_date": D, "end_date": D,
                  "item_discount_rate": F, "shipping_subsidy_vnd": I},
    "customers": {"customer_id": S, "customer_label": S, "city": S, "registered_date": D,
                  "acquisition_channel": S, "age_band": S},
    "sellers": {"seller_id": S, "seller_label": S, "origin_city": S, "seller_tier": S,
                "onboarded_date": D, "fulfillment_model": S},
    "products": {"product_id": S, "seller_id": S, "product_label": S, "category": S,
                 "list_price_vnd": I, "unit_cost_vnd": I, "weight_kg": F},
    "orders": {"order_id": S, "customer_id": S, "seller_id": S, "campaign_id": S,
               "ordered_at": T, "order_status": S, "delivery_city": S,
               "gross_merchandise_vnd": I, "item_discount_vnd": I, "shipping_fee_vnd": I,
               "shipping_subsidy_vnd": I, "customer_due_vnd": I, "cancelled_at": T},
    "order_items": {"order_item_id": S, "order_id": S, "product_id": S, "quantity": I,
                    "unit_price_vnd": I, "gross_item_vnd": I, "discount_item_vnd": I,
                    "net_item_vnd": I, "cost_item_vnd": I},
    "payments": {"payment_id": S, "order_id": S, "payment_at": T, "payment_type": S,
                 "payment_status": S, "payment_method": S, "amount_vnd": I,
                 "currency": S, "refund_reason": S},
    "shipments": {"shipment_id": S, "order_id": S, "carrier": S, "confirmed_at": T,
                  "handed_over_at": T, "promised_at": T, "delivered_at": T,
                  "shipment_status": S, "shipping_cost_vnd": I},
    "reviews": {"review_id": S, "order_id": S, "reviewed_at": T, "rating": I, "comment": S},
}


# ===== DỊCH TIẾNG VIỆT -> TIẾNG ANH =====
# Cột được dịch (chỉ cột chữ có tiếng Việt; các cột chữ khác vốn đã là tiếng Anh).
TRANSLATE_COLS = {
    "customers": ["customer_label", "city"],
    "sellers": ["seller_label", "origin_city"],
    "products": ["product_label"],
    "orders": ["delivery_city"],
    "reviews": ["comment"],
}


def load_mapping() -> dict:
    """Đọc bảng tra, kiểm tra 1-1, trả về {(table, column): {vi: en}}."""
    m = pd.read_csv(MAPPING_PATH, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    if m.duplicated(["table", "column", "vi_value"]).any():
        raise ValueError("value_mapping: trùng (table, column, vi_value)")
    # 1-1 trên toàn bộ file: cùng vi -> cùng en ở mọi bảng; khác vi -> khác en
    for a, b in [("vi_value", "en_value"), ("en_value", "vi_value")]:
        bad = m.groupby(a)[b].nunique()
        if (bad > 1).any():
            raise ValueError(f"value_mapping không 1-1, {a} ra nhiều {b}: {list(bad[bad > 1].index)[:10]}")
    pairs = {(t, c) for t, cols in TRANSLATE_COLS.items() for c in cols}
    in_file = set(zip(m["table"], m["column"]))
    if pairs != in_file:
        raise ValueError(f"value_mapping lệch danh sách cột dịch: thiếu {pairs - in_file}, thừa {in_file - pairs}")
    return {k: dict(zip(g["vi_value"], g["en_value"])) for k, g in m.groupby(["table", "column"])}


def translate(table: str, raw: pd.DataFrame, mapping: dict) -> pd.DataFrame:
    """Chỉ thay giá trị theo bảng tra; giá trị không có trong bảng tra -> raise."""
    df = raw.copy()
    for col in TRANSLATE_COLS.get(table, []):
        lut = mapping[(table, col)]
        missing = sorted(set(df[col].dropna()) - set(lut))
        if missing:
            raise ValueError(f"{table}.{col}: {len(missing)} giá trị chưa có trong mapping: {missing[:20]}")
        df[col] = df[col].map(lut)          # null -> null (NaN không có trong lut)
    return df


def verify(table: str, raw: pd.DataFrame, tr: pd.DataFrame, mapping: dict, vi_values: set) -> dict:
    """Kiểm chứng việc dịch không đổi data. Sai -> raise."""
    def fail(msg):
        raise AssertionError(f"[kiểm chứng] {table}: {msg}")

    cols = TRANSLATE_COLS.get(table, [])
    # giá trị chỉ có ở phía tiếng Việt (loại tên giữ nguyên như "Da Nang")
    vi_only = vi_values - {en for lut in mapping.values() for en in lut.values()}
    # 1) Hình dạng bảng
    if raw.shape != tr.shape:
        fail(f"shape đổi {raw.shape} -> {tr.shape}")
    if list(raw.columns) != list(tr.columns):
        fail("tên/thứ tự cột đổi")
    if not raw.index.equals(tr.index):
        fail("thứ tự dòng đổi")
    # 2) Cột không dịch: giống hệt từng ô (equals coi null cùng vị trí là bằng)
    untouched = [c for c in raw.columns if c not in cols]
    for c in untouched:
        if not raw[c].equals(tr[c]):
            fail(f"cột không dịch {c} bị đổi")
    # 3) Cột dịch: vị trí null, số giá trị khác nhau, dịch ngược ra đúng bản gốc
    for c in cols:
        if not raw[c].isna().equals(tr[c].isna()):
            fail(f"{c}: vị trí null đổi")
        if raw[c].nunique(dropna=False) != tr[c].nunique(dropna=False):
            fail(f"{c}: số giá trị khác nhau đổi")
        inverse = {en: vi for vi, en in mapping[(table, c)].items()}
        if not tr[c].map(inverse).equals(raw[c]):
            fail(f"{c}: dịch ngược không ra đúng bản gốc")
    # 4) Không lọt tiếng Việt ở cột chữ khác: không chứa giá trị vi nào của bảng tra
    for c in untouched:
        if SCHEMAS[table][c] != S:
            continue
        leaked = set(tr[c].dropna()) & vi_only
        if leaked:
            fail(f"{c}: còn giá trị tiếng Việt chưa dịch {sorted(leaked)[:10]}")
    return {"rows": len(tr), "cols": tr.shape[1], "translated": cols, "untouched_ok": len(untouched)}


def read_translate_cast(table: str, schema: dict, mapping: dict, vi_values: set):
    path = DATA_DIR / f"{table}.csv"
    # utf-8-sig: bỏ ký tự BOM đầu file; chỉ ô rỗng mới là null
    raw = pd.read_csv(path, dtype=str, encoding="utf-8-sig",
                      keep_default_na=False, na_values=[""])

    # Cột trong file phải khớp đúng schema (đúng tên, đúng thứ tự)
    if list(raw.columns) != list(schema):
        raise ValueError(f"{table}: cột không khớp schema\n file:   {list(raw.columns)}\n schema: {list(schema)}")

    # Dịch khi mọi cột còn là chuỗi gốc -> so sánh gốc vs dịch từng ô không bị nhiễu do ép kiểu
    df = translate(table, raw, mapping)
    report = verify(table, raw, df, mapping, vi_values)

    for col, typ in schema.items():
        s = df[col]
        if typ == I:
            df[col] = pd.to_numeric(s, errors="raise").astype("Int64")
        elif typ == F:
            df[col] = pd.to_numeric(s, errors="raise").astype("float64")
        elif typ == D:
            df[col] = pd.to_datetime(s, format="%Y-%m-%d", errors="raise").dt.date
        elif typ == T:
            df[col] = pd.to_datetime(s, format="%Y-%m-%d %H:%M:%S", errors="raise")
        # STRING: giữ nguyên
    return df, report


def main(dry_run: bool):
    mapping = load_mapping()
    vi_values = {vi for lut in mapping.values() for vi in lut}
    frames, reports = {}, {}
    for table, schema in SCHEMAS.items():
        df, reports[table] = read_translate_cast(table, schema, mapping, vi_values)
        frames[table] = df
        print(f"[đọc] {table:<12} {len(df):>7,} dòng  {df.shape[1]} cột  null: "
              f"{ {c: int(n) for c, n in df.isna().sum().items() if n} }")

    print("\n[kiểm chứng dịch] shape/cột/thứ tự dòng · cột không dịch giống hệt · null · số giá trị · dịch ngược")
    for table, r in reports.items():
        print(f"  {table:<12} {r['rows']:>7,} dòng {r['cols']:>2} cột | "
              f"{r['untouched_ok']:>2} cột giữ nguyên OK | dịch: {', '.join(r['translated']) or '-'} -> OK")

    if dry_run:
        print("\n--dry-run: dừng trước khi upload.")
        return

    from google.cloud import bigquery
    from google.oauth2 import service_account

    creds = service_account.Credentials.from_service_account_file(KEY_PATH)
    client = bigquery.Client(credentials=creds, project=PROJECT_ID)

    print()
    for table, df in frames.items():
        table_ref = f"{PROJECT_ID}.{DATASET_ID}.{table}"
        job_config = bigquery.LoadJobConfig(
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            schema=[bigquery.SchemaField(c, t) for c, t in SCHEMAS[table].items()],
        )
        client.load_table_from_dataframe(df, table_ref, job_config=job_config).result()
        n_bq = client.get_table(table_ref).num_rows
        status = "OK" if n_bq == len(df) else "LỆCH"
        print(f"[load] {table_ref:<40} CSV {len(df):>7,} | BQ {n_bq:>7,}  {status}")


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)
