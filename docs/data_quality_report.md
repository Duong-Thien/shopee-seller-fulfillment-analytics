# Data Quality Report — Shopee Seller Performance & Fulfillment

> **Synthetic simulated data.** Kỳ 2026-01-01 → 2026-06-30, snapshot `2026-07-01 00:00:00` (giờ VN, kiểu `DATETIME`).
> Nguồn số liệu: `dbt/analyses/qa_01…qa_07.sql` (chạy trên `Dan_Shopee_raw`) và test dbt (`dbt build`).
> Cập nhật: 18/12/2026.

## 1. Tóm tắt

| Nhóm kiểm tra | Kết quả |
|---|---|
| Khóa chính / khóa ngoại (42 source test: unique, not_null, relationships, accepted_values) | 42/42 PASS |
| Luật thời gian (18 luật, `qa_01`) | 0 vi phạm |
| Trạng thái đơn ↔ vận đơn (`qa_02`) | Khớp 100% |
| Nhất quán tiền orders ↔ order_items (13 luật, `qa_07`) | 0 vi phạm |
| Đối soát mart ↔ raw (số đơn, Σ gross, Σ discount, Σ customer_due, Σ payment, Σ item) | Khớp tuyệt đối |

Data **sạch về cấu trúc**. Các mục dưới đây không phải lỗi mà là **đặc điểm nghiệp vụ dễ bị tính sai**, mỗi mục kèm cách xử lý trong pipeline.

## 2. Danh sách issue

| # | Issue | Bảng / cột | Số dòng | Tác động nếu bỏ qua | Cách xử lý |
|---|---|---|---|---|---|
| 1 | Payments 1:N với đơn (retry khi failed, refund) | `payments.order_id` | 6.560 đơn có ≥ 2 dòng payment (max 3) | Join thẳng orders–payments nhân bản GMV (fan-out) | Gom về cấp đơn ở `int_order_payments` trước khi join; test đối soát `recon_fct_orders_vs_raw` |
| 2 | Order items 1:N với đơn | `order_items.order_id` | 99.569 dòng / 50.000 đơn | Fan-out tương tự; đếm dòng ≠ đếm đơn | Gom ở `int_order_items`; KPI đếm `order_id` trên `fct_orders` |
| 3 | Payment failed / pending không phải tiền thật | `payments.payment_status` | 3.834 failed (13,72 tỷ) · 8 pending (35,6 triệu) | Cộng nhầm làm thổi phồng tiền thu 7,8% | Chỉ `success` vào `net_captured_vnd` / `signed_amount_vnd` |
| 4 | Refund gồm 2 loại | `payments.refund_reason` | 1.643 `order_cancelled` (5,73 tỷ, hoàn 100%) · 1.340 `partial_return` (1,43 tỷ, trên đơn delivered) | Gộp chung thì không tách được hủy vs trả hàng | Tách `refund_cancelled_vnd`, `refund_partial_return_vnd` ở cấp đơn |
| 5 | Đơn chưa có payment nào | `payments` (thiếu) | 917 đơn: 726 cancelled, 141 shipped, 50 processing | Tưởng là lỗi mất dữ liệu | COD chỉ ghi nhận khi giao (COD chỉ xuất hiện ở đơn delivered) → đơn chưa giao/hủy chưa thu tiền. Giữ nguyên, `payment_method` null |
| 6 | Vận đơn in_transit chưa có `delivered_at` | `shipments.delivered_at` | 528 null | Đưa vào mẫu số on-time sẽ sai | `is_late` / `is_on_time` = null khi chưa giao; test `assert_late_flag_only_delivered` |
| 7 | Hạn giao sau snapshot | `shipments.promised_at` | 943 vận đơn (472 in_transit + 471 đã giao sớm) | Tính in_transit là trễ khi chưa tới hạn | Overdue backlog chỉ tính in_transit có `promised_at < snapshot` = **56** vận đơn |
| 8 | Đơn chưa bàn giao không có vận đơn | `shipments` (thiếu) | 2.369 cancelled + 185 processing | Inner join làm mất đơn khỏi mẫu số hủy | `fct_orders` left join shipments; không lọc dòng |
| 9 | SLA khác nhau theo tuyến | `promised_at − ordered_at` | Nội tỉnh: đúng **3,0 ngày** (7.945 vận đơn) · liên tỉnh: đúng **5,0 ngày** (39.501) | So late rate nội vs liên tỉnh mà không biết SLA khác nhau → kết luận sai | Cột `sla_days`, `is_intra_city`, `route_type`; test `assert_durations_non_negative` khóa SLA ∈ {3, 5} |
| 10 | Mọi đơn đều có discount, kể cả ngoài campaign | `orders.item_discount_vnd` | 37.948 đơn ngoài campaign có discount (TB 1,5% gross; campaign 8%) | Tưởng discount = campaign | Ghi chú trong Glossary; so campaign vs ngày thường dùng chênh lệch, không dùng "có/không discount" |
| 11 | Số đơn / seller khá đều | `orders.seller_id` | Min 295 · P50 333 · max 384 đơn/seller; 150/150 seller ≥ 200 đơn | Ngưỡng 200 đơn **không loại seller nào** ở cấp seller | Giữ ngưỡng ≥ 200 cho seller; ngưỡng mẫu thực sự cần ở cấp seller × carrier / tuyến × tháng (Ngày 2) |
| 12 | Review chỉ có ở đơn delivered, thiếu review ≠ 0 điểm | `reviews` | 33.340 review / 46.918 đơn delivered (71%) · 6.691 comment null | Fill 0 sẽ kéo rating xuống | Giữ null; `has_review`, AVG chỉ trên đơn có review |
| 13 | Cohort cuối kỳ chưa đủ thời gian | `orders.ordered_at` | Đơn processing đặt từ 27/06; shipped từ 21/06 | Late/cancel rate tháng 6 chưa ổn định; repeat 30 ngày bị cắt | Repeat chỉ tính khách có t0 + 30 ngày ≤ snapshot (9.706 / 10.249 khách); ghi chú tháng 6 trên dashboard |
| 14 | Hai đường lọc seller → items | `products.seller_id` & `orders.seller_id` | 99.569 dòng item (0 dòng lệch seller, `qa_07`) | Power BI mơ hồ / lọc đôi | `fct_order_items.seller_id` lấy từ đơn; `dim_product.seller_id` chỉ là thuộc tính, không tạo quan hệ |
| 15 | Giá trị raw trên BQ đã dịch sang tiếng Anh | `city`, `*_label`, `comment` | 13.671 giá trị ánh xạ | Raw trên BQ ≠ CSV từng chữ | Bảng tra `mappings/value_mapping.csv`, kiểm chứng 2 chiều trong `python/01_load_raw.py` |

## 3. Chi tiết luật thời gian (`qa_01`)

Tất cả = 0 vi phạm: `ordered_at` trong kỳ · không timestamp nào > snapshot (ordered, cancelled, handed_over, delivered, payment, review) · `ordered ≤ confirmed ≤ handed_over ≤ delivered` · `promised > ordered` · `cancelled_at` có ⇔ status = cancelled (2.369) · `cancelled_at ≥ ordered_at` · `reviewed_at ≥ delivered_at` · `payment_at ≥ ordered_at` · refund không trước charge success.

## 4. Ma trận trạng thái (`qa_02`)

| order_status | shipment_status | Số đơn |
|---|---|---|
| cancelled | (không có vận đơn) | 2.369 |
| processing | (không có vận đơn) | 185 |
| shipped | in_transit | 528 |
| delivered | delivered | 46.918 |

## 5. Hạ tầng (không phải data)

Project `jda-k1` đang ở **BigQuery sandbox (billing tắt)**: query SELECT và load job chạy được, nhưng `CREATE TABLE/VIEW` bị chặn trừ khi dataset có default expiration ≤ 60 ngày. dbt có chế độ `--vars '{dry: true}'` (mọi model ephemeral) để chạy toàn bộ test chỉ bằng SELECT.
