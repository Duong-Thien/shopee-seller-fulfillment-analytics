# Đối soát KPI: DAX (Power BI) vs SQL (mart)

> Data synthetic. Kiểm checklist 13.8: cùng KPI, cùng bộ lọc, hai đường tính độc lập phải ra cùng số.

**Cách lấy số**
- **DAX**: chạy measure của `_Measures` trên model đang mở trong Power BI Desktop (cùng engine với visual), query [`pbi/dax/kpi_reconciliation.dax`](../pbi/dax/kpi_reconciliation.dax), chạy bằng [`python/run_dax.ps1`](../python/run_dax.ps1). Giá trị toàn kỳ trùng với thẻ KPI trang Executive (thẻ không có filter).
- **SQL**: [`dbt/analyses/kpi_reconciliation.sql`](../dbt/analyses/kpi_reconciliation.sql) trên `Dan_Shopee_mart` (`dbt compile`, chạy SQL đã compile; chỉ đọc).
- Ngày lọc theo đúng quan hệ DAX dùng: Orders / GMV / Cancellation theo **ngày đặt**; On-time và 30-day repeat theo **ngày giao** (`USERELATIONSHIP`); Net captured cash theo **ngày thanh toán**.
- Ngày kiểm: 2026-12-23.

## 1. Toàn kỳ (01/01–30/06/2026, không filter)

| KPI | Định nghĩa (tử / mẫu) | DAX | SQL | Chênh lệch |
|---|---|---:|---:|---:|
| Orders | COUNT đơn (mọi trạng thái) | 50.000 | 50.000 | 0 |
| Delivered GMV (VND) | Σ gross_merchandise, đơn delivered | 172.491.430.000 | 172.491.430.000 | 0 |
| On-time delivery rate | on-time 41.933 / delivered 46.918 | 89,375% | 89,375% | 0 |
| Cancellation rate | cancelled 2.369 / orders 50.000 | 4,738% | 4,738% | 0 |
| Net captured cash (VND) | Σ charge success − refund success | 168.797.635.000 | 168.797.635.000 | 0 |
| 30-day repeat rate | repeat 4.041 / eligible 9.706 | 41,634% | 41,634% | 0 |

## 2. Lát cắt: tháng 3 × Carrier_B

| KPI | Bộ lọc thực tế | DAX | SQL | Chênh lệch |
|---|---|---:|---:|---:|
| Orders | đặt tháng 3, carrier = Carrier_B_SIM | 1.598 | 1.598 | 0 |
| Delivered GMV (VND) | như trên | 5.983.150.000 | 5.983.150.000 | 0 |
| On-time delivery rate | giao tháng 3, Carrier_B: 1.512 / 1.605 | 94,206% | 94,206% | 0 |
| Cancellation rate | đặt tháng 3, Carrier_B: 0 hủy | (BLANK) | 0,0% | xem ghi chú 1 |
| Net captured cash (VND) | thanh toán tháng 3; **carrier không áp** | 28.796.595.000 | 28.796.595.000 | 0, xem ghi chú 2 |
| 30-day repeat rate | first delivery tháng 3, Carrier_B: 87 / 285 | 30,526% | 30,526% | 0 |

Đối chứng chỉ lọc tháng 3 (không carrier): Orders 8.430 · Delivered GMV 29.659.360.000 · On-time 94,243% (7.596 / 8.060) · Cancellation 3,986% (336 / 8.430) · Net cash 28.796.595.000 · Repeat 32,342% (511 / 1.580). DAX = SQL ở mọi ô.

**Ghi chú**
1. Đơn bị hủy không có vận đơn nên không có carrier. Lọc theo carrier thì số hủy = 0: DAX trả BLANK (measure `Cancelled Orders` không có dòng), SQL trả 0. Hai bên không mâu thuẫn, nhưng **Cancellation rate không nên cắt theo carrier**. Dashboard không đặt KPI này cạnh slicer Carrier.
2. `fct_payments` không nối `dim_carrier` (model chỉ nối payments với seller, customer, ngày thanh toán). Vì vậy slicer Carrier không đổi Net captured cash, đúng như SQL không lọc carrier. Muốn cắt tiền theo carrier phải đi qua `fct_orders`, việc này không cần cho 9 câu hỏi.
3. 30-day repeat được đếm trên dòng đơn first delivered của khách (cờ `is_repeat_eligible_30d`, `is_repeat_30d`), nên lọc theo carrier nghĩa là "khách có đơn giao đầu tiên do Carrier_B giao".

**Kết luận:** 6 KPI × 3 phạm vi khớp tuyệt đối (chênh lệch 0). Các measure DAX tính đúng như SQL trên mart, cùng mẫu số và cùng trục ngày.

## 3. Slicer trang Fulfillment: 5 tình huống lọc (checklist 5.5, 13.5)

**Thiết kế**
- 2 slicer áp cho cả trang: **Order month** (`dim_date[month_label]`, chỉ Jan–Jun) và **Carrier** (`dim_carrier[carrier_name]`), dropdown, chọn nhiều.
- Để slicer lọc đúng, `ana_carrier_weekly` và `ana_carrier_route_month` nối một chiều với `dim_carrier` (carrier) và `dim_date` (`order_week` / `ordered_month`). Các bảng `ana_*` khác không nối dimension.
- Bảng carrier dùng `Late Rate (order cohort)` theo ngày đặt, cùng trục với weekly và heatmap. Như vậy cả trang dùng một nghĩa của "tháng" (tháng đặt).
- **Không bị lọc** (ghi trên trang): biểu đồ SLA scenario và Top routes, vì đó là kết quả cả kỳ. Không đặt Cancellation hay Net cash trên trang này (đơn hủy không có carrier; payments không nối carrier, xem ghi chú 1–2).
- Weekly: một tuần thuộc tháng chứa **ngày đầu tuần** (thứ Hai). Tuần 30/03 thuộc tháng 3 nhưng chứa đơn đặt 01–05/04.

**Kết quả** (SQL: [`dbt/analyses/slicer_scenarios.sql`](../dbt/analyses/slicer_scenarios.sql); DAX: [`pbi/dax/slicer_scenarios.dax`](../pbi/dax/slicer_scenarios.dax), cùng filter context với slicer)

| # | Tình huống | Late rate (cohort, bảng carrier) | Overdue backlog | Transit P90 (h) | Weekly late rate | Heatmap late rate | DAX = SQL (23/12) |
|---|---|---:|---:|---:|---:|---:|---|
| S1 | Không chọn (reset) | 10,73% | 56 | 79,1 | 10,78% | 10,73% | ✅ |
| S2 | Tháng 4 | 15,07% | 0 | 85,5 | 13,45% | 15,07% | ✅ |
| S3 | Carrier_B | 22,25% | 48 | 138,6 | 22,90% | 22,25% | ✅ |
| S4 | Tháng 3 × Carrier_B | 5,88% | 0 | 71,2 | 13,01% | 5,88% | ✅ |
| S5 | Tháng 4–6 × Carrier_A + SPX (chọn nhiều) | 9,77% | 8 | 72,6 | 9,38% | 9,77% | ✅ |

Mọi ô DAX = SQL, chênh lệch 0 (DAX chạy trên Desktop sau Refresh 23/12). Overdue backlog = 0 ở S2, S4: DAX trả BLANK, SQL trả 0 (không có dòng nào), ô KPI hiện trống chứ không hiện 0 giả (13.6). Reset: bỏ chọn cả hai slicer thì quay về S1.

Đọc kết quả:
- S4: weekly (13,0%) cao hơn cohort tháng (5,9%) vì tuần 30/03 chứa đơn đặt 01–05/04, sau điểm gãy của Carrier_B. Đây là quy ước gán tuần vào tháng, không phải lỗi. Tiêu đề chart weekly nêu rõ tuần 30/03.
- S2, S4: overdue backlog = 0 vì backlog chỉ có ở đơn đặt cuối kỳ (tháng 6).
- Heatmap = late rate cohort ở mọi tình huống, vì cả hai cùng đếm late incl. backlog / resolved theo tháng đặt.
