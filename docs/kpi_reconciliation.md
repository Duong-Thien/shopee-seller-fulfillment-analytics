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
