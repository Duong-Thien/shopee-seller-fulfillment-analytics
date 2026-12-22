# Model dữ liệu (mart `Dan_Shopee_mart` và model Power BI)

> Data synthetic. Sơ đồ dưới là model mình dùng trong Power BI (Import mode), dựng từ các model dbt trong `dbt/models/marts/`. Quan hệ Power BI sinh bằng `python/20_build_pbi.py` (`RELATIONSHIPS`).

## 1. Sơ đồ

```mermaid
erDiagram
    dim_date      ||--o{ fct_orders       : "ordered_date (active)"
    dim_date      ||--o{ fct_orders       : "delivered_date (inactive)"
    dim_date      ||--o{ fct_order_items  : "ordered_date"
    dim_date      ||--o{ fct_payments     : "payment_date (inactive)"
    dim_customer  ||--o{ fct_orders       : customer_id
    dim_customer  ||--o{ fct_payments     : customer_id
    dim_seller    ||--o{ fct_orders       : seller_id
    dim_seller    ||--o{ fct_order_items  : "seller_id (from the order)"
    dim_seller    ||--o{ fct_payments     : seller_id
    dim_campaign  |o--o{ fct_orders       : "campaign_id (null = normal day)"
    dim_carrier   |o--o{ fct_orders       : "carrier (null = not handed over)"
    dim_product   ||--o{ fct_order_items  : product_id
    dim_carrier   ||--o{ ana_carrier_weekly      : carrier
    dim_date      ||--o{ ana_carrier_weekly      : order_week
    dim_carrier   ||--o{ ana_carrier_route_month : carrier
    dim_date      ||--o{ ana_carrier_route_month : ordered_month

    fct_orders {
        string order_id PK
        string customer_id FK
        string seller_id FK
        string campaign_id FK
        string carrier FK
        date ordered_date FK
        date delivered_date FK
        int gross_merchandise_vnd
        int net_captured_vnd
        bool is_late
        bool is_late_incl_backlog
    }
    fct_order_items {
        string order_item_id PK
        string order_id
        string product_id FK
        string seller_id FK
        date ordered_date FK
        int gross_item_vnd
    }
    fct_payments {
        string payment_id PK
        string order_id
        string seller_id FK
        string customer_id FK
        date payment_date FK
        int signed_amount_vnd
    }
    dim_date { date date_day PK }
    dim_customer { string customer_id PK }
    dim_seller { string seller_id PK }
    dim_product { string product_id PK }
    dim_campaign { string campaign_id PK }
    dim_carrier { string carrier PK }
```

Mọi quan hệ là **N:1, lọc một chiều** từ dim xuống fact. Không có quan hệ fact ↔ fact: `fct_order_items` và `fct_payments` mang sẵn `seller_id`, `customer_id`, ngày, nên không cần nối qua `fct_orders`.

## 2. Phân loại bảng

| Bảng | Loại | Grain (1 dòng là) | Ghi chú |
|---|---|---|---|
| `fct_orders` | Fact (order_360) | 1 đơn con của 1 seller | Payments, shipment, review đã **gom về cấp đơn trước khi join**, nên không có fan-out khi cộng tiền |
| `fct_order_items` | Fact | 1 dòng SKU trong đơn | Dùng cho category mix và đối soát Σ item = Σ order |
| `fct_payments` | Fact (sự kiện) | 1 lần charge/refund | Chỉ `payment_status = success` tác động tiền; theo ngày thanh toán |
| `dim_date` | Dimension (role-playing) | 1 ngày, 01/01–31/07/2026 | Date table chính thức; tháng, tuần ISO, cờ ngày campaign |
| `dim_customer`, `dim_seller`, `dim_product`, `dim_campaign`, `dim_carrier` | Dimension | 1 khách / seller / SKU / campaign / hãng | `dim_seller` lấy tier và fulfillment model **tại đầu kỳ** |
| `ana_*` (21 bảng) | Aggregate / kết quả phân tích | Theo từng bảng (tháng, tuần × carrier, seller, tuyến…) | Không nối dim, trừ 2 bảng carrier × thời gian ở trên (cho slicer trang Fulfillment) |
| Bridge | Không có | | Đơn thuộc đúng 1 seller; không có quan hệ N:N |
| Snapshot | Không có bảng riêng | | Trạng thái là **as-of 2026-07-01 00:00** (overdue backlog, censor repeat), ghi trong Glossary |

## 3. Đường lọc

- **Dim → fact, một chiều.** Không bật lọc hai chiều nên không có vòng lọc, và chọn một fact không lọc ngược sang dim khác.
- **Chỉ một đường seller → items.** Data nguồn có hai đường: seller → products → items và seller → orders → items. Model chỉ giữ `dim_seller → fct_order_items.seller_id` (seller lấy từ đơn); `dim_product.seller_id` chỉ là thuộc tính, **không** nối với `dim_seller`. Nếu bật cả hai đường thì Power BI báo đường lọc mơ hồ, và kết quả phụ thuộc đường nó chọn.
- **Role-playing date.** `dim_date` active với `fct_orders.ordered_date` (cohort tháng đặt, dùng cho hầu hết KPI). Hai quan hệ inactive được bật trong measure bằng `USERELATIONSHIP`:
  - `delivered_date`: On-time delivery rate, 30-day repeat (cohort first delivered);
  - `payment_date`: Charge success, Refund success, Net captured cash.

  Ví dụ: cùng slicer "Tháng 3", Orders là đơn **đặt** trong tháng 3, On-time là đơn **giao** trong tháng 3, Net cash là tiền **thanh toán** trong tháng 3. Glossary ghi rõ từng KPI theo ngày nào.
- **Bộ lọc không tới được** (thiết kế có chủ ý, đã kiểm trong `docs/kpi_reconciliation.md`): carrier không lọc `fct_payments`; đơn hủy không có carrier.

## 4. Vì sao không join raw rồi SUM

Một đơn có nhiều item và nhiều payment. Join `orders × items × payments` rồi cộng `gross_merchandise_vnd` sẽ nhân tiền theo số item × số payment. Mart gom payments (`int_order_payments`) và items (`int_order_items`) về 1 dòng/đơn trước, rồi mới join vào `fct_orders`. Test `recon_fct_orders_vs_raw` kiểm tổng đơn, gross, discount, customer_due bằng raw.
