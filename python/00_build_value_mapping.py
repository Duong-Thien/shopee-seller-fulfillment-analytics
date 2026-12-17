"""
00_build_value_mapping.py
Sinh mappings/value_mapping.csv (table, column, vi_value, en_value) từ data_raw/.
Chỉ chạy lại khi data gốc đổi. Script nạp (01_load_raw.py) chỉ TRA file này, không tự dịch.

Quy tắc dịch:
- Địa danh: Ho Chi Minh -> Ho Chi Minh City; Ha Noi giữ "Ha Noi" (theo yêu cầu),
  các tên khác giữ cách viết quốc tế thông dụng (vẫn ghi vào bảng tra cho đủ).
- Label mô phỏng: thay tiền tố tiếng Việt, GIỮ NGUYÊN phần số (kể cả số 0 đứng đầu).
- reviews.comment: dịch theo bảng COMMENT (Title Case), null giữ null.
"""
import re
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data_raw"
OUT = BASE / "mappings" / "value_mapping.csv"

CITY = {
    "Ha Noi": "Ha Noi",
    "Ho Chi Minh": "Ho Chi Minh City",
    "Da Nang": "Da Nang",
    "Hai Phong": "Hai Phong",
    "Can Tho": "Can Tho",
    "Binh Duong": "Binh Duong",
}
# (bảng, cột) -> regex tiền tố tiếng Việt, tiền tố tiếng Anh
LABEL = {
    ("customers", "customer_label"): (r"Khach hang mo phong (\d+)", "Customer"),
    ("sellers", "seller_label"): (r"Seller mo phong (\d+)", "Seller"),
    ("products", "product_label"): (r"San pham mo phong (\d+)", "Product"),
}
COMMENT = {
    "Hai long": "Satisfied",
    "Giao cham": "Slow Delivery",
    "Can cai thien": "Needs Improvement",
}
CITY_COLS = [("customers", "city"), ("sellers", "origin_city"), ("orders", "delivery_city")]


def distinct(table, col):
    s = pd.read_csv(DATA_DIR / f"{table}.csv", dtype=str, encoding="utf-8-sig",
                    keep_default_na=False, na_values=[""], usecols=[col])[col]
    return sorted(s.dropna().unique())


rows = []
for t, c in CITY_COLS:
    for v in distinct(t, c):
        if v not in CITY:
            raise ValueError(f"{t}.{c}: địa danh chưa có quy tắc dịch: {v!r}")
        rows.append((t, c, v, CITY[v]))

for (t, c), (pattern, en_prefix) in LABEL.items():
    for v in distinct(t, c):
        m = re.fullmatch(pattern, v)
        if not m:
            raise ValueError(f"{t}.{c}: label không đúng mẫu: {v!r}")
        rows.append((t, c, v, f"{en_prefix} {m.group(1)}"))

for v in distinct("reviews", "comment"):
    if v not in COMMENT:
        raise ValueError(f"reviews.comment: chưa có bản dịch: {v!r}")
    rows.append(("reviews", "comment", v, COMMENT[v]))

out = pd.DataFrame(rows, columns=["table", "column", "vi_value", "en_value"])
OUT.parent.mkdir(exist_ok=True)
out.to_csv(OUT, index=False, encoding="utf-8")
print(f"Đã ghi {OUT.relative_to(BASE)}: {len(out):,} dòng")
print(out.groupby(["table", "column"]).size().to_string())
