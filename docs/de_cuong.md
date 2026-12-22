# Đề cương phân tích — Shopee Seller Performance & Fulfillment (v1)

> Data **synthetic** (mô phỏng), không phải vận hành thật của Shopee. Kỳ **01/01–30/06/2026**, snapshot **2026-07-01 00:00:00**, timezone **Asia/Ho_Chi_Minh**, tiền **VND**. Timestamp là giờ VN không kèm múi giờ (`DATETIME`); không có dữ liệu sau snapshot.
> Mentor review: gộp vào lần review bản v1 (checklist 1.6), không review riêng đề cương.

## 1. Người dùng và quyết định

| Người dùng | Quyết định cần hỗ trợ | Nếu kết quả khác thì họ làm khác gì |
|---|---|---|
| **Head of Operations** | Đổi phân bổ hãng vận chuyển theo tuyến/tỉnh | Nếu trễ do một hãng trên một vùng thì chuyển đơn vùng đó sang hãng khác và làm việc với hãng. Nếu trễ đều ở mọi hãng thì xem lại năng lực và SLA chung, không đổi hãng. |
| **Head of Operations + Commercial** | Giữ hay đổi lời hứa giao (SLA) nội tỉnh 3 ngày | Nếu transit nội tỉnh ngắn hơn liên tỉnh thì giữ 3 ngày và ép hãng. Nếu transit như nhau thì lời hứa 3 ngày là nguyên nhân: thử 4 ngày (A/B) và đo conversion. |
| **Seller Management** | Chọn seller để can thiệp (coaching, SLA bàn giao, phạt) | Nếu seller trễ vì xử lý chậm thì đặt mục tiêu bàn giao cho seller. Nếu trễ vì carrier thì không phạt seller. Nếu chỉ là mẫu nhỏ thì không xếp hạng. |
| **Commercial** | Thiết kế campaign: mức giảm giá, trợ giá ship, năng lực giao ngày event | Nếu campaign làm tăng trễ và hủy thì đặt trước năng lực carrier hoặc nới lời hứa giao ngày event. Nếu trợ giá không đổi hành vi thì xem lại mức trợ giá. |

## 2. Chín câu hỏi

Nguồn: `Dan_Shopee_mart` (dbt). `fct_orders` = order_360, 1 dòng/đơn con (payments, shipment, review đã gom về đơn trước khi join).

| # | Câu hỏi | Bảng nguồn | Metric | Mẫu số / phạm vi | Trang |
|---|---|---|---|---|---|
| 1 | Đơn, delivered, GMV theo tháng; tăng do số đơn hay giá trị/đơn | `fct_orders`, `ana_monthly_trend` | Orders placed, Delivered GMV, Delivered AOV | Cohort tháng đặt; AOV = net merchandise / delivered | Executive |
| 2 | Campaign tạo bao nhiêu đơn; hủy, trợ giá, trễ so với ngày thường | `ana_campaign_month`, `ana_campaign_late`, `ana_campaign_promo` | Orders/day, cancellation, discount, subsidy, late rate | So trong **cùng tháng**, cùng carrier × loại tuyến | Campaign & cash, Commercial |
| 3 | Seller hủy/trễ cao **và** đủ đơn | `ana_seller_scorecard`, `ana_seller_month` | Late rate + Wilson CI 95%, cancellation | Đơn delivered; ngưỡng ≥ 200 đơn delivered | Seller |
| 4 | Trễ do seller xử lý hay carrier giao | `int_late_orders`, `ana_late_root_cause` | Processing / transit P50, P90; nhóm nguyên nhân | Đơn trễ gồm overdue backlog; mỗi đơn đúng 1 nhóm | Executive, Fulfillment |
| 5 | Carrier đổi chất lượng theo thời gian, khu vực | `ana_carrier_weekly`, `ana_carrier_route_month` | Late rate (cohort) | Delivered + overdue backlog, cùng tuyến origin → destination | Fulfillment |
| 6 | Review thấp liên hệ với trễ, category, seller | `ana_rating_by_late`, `ana_rating_confounding` | Avg rating, 1–2★ share | Đơn delivered **có review** (thiếu review ≠ 0) | Commercial |
| 7 | GMV → hàng sau giảm → tiền thu → hoàn | `ana_cash_reconciliation`, `fct_payments` | Net captured cash | Chỉ payment success; theo trạng thái đơn | Campaign & cash |
| 8 | Khách mua lại đóng góp bao nhiêu | `ana_repeat_cohort`, `ana_repeat_contribution` | 30-day repeat rate | Khách first delivered có đủ 30 ngày quan sát | Executive |
| 9 | Chỉ xử lý 10 seller + 3 tuyến: chọn ai, đo bằng gì | `ana_q9_scenarios`, scorecard seller/tuyến | Đơn trễ tránh được | 5.041 đơn trễ; các nhóm loại trừ nhau | Executive, Action |

Định nghĩa đã chốt (18/12): on-time theo **ngày giao**; xu hướng theo tuần/tháng đặt dùng late **incl. overdue backlog**. Repeat: t0 = delivered_at sớm nhất, có đơn sau không cancelled trong (t0, t0 + 30 ngày]. Brief gốc ghi "đơn delivered tiếp theo"; mình chọn đơn đặt không hủy để không phụ thuộc thời gian giao của đơn sau.

## 3. Phạm vi

- **Core** (trả lời 9 câu, 14 KPI): pipeline raw → dbt mart → Power BI; QA dữ liệu; phân tích trễ theo seller/carrier/tuyến/SLA; đối soát tiền; repeat 30 ngày; kịch bản câu 9 và trang Action.
- **Mở rộng** (làm sau khi core xong): category mix và trợ giá theo campaign, phân bố đơn/khách, kiểm confounding cho rating, trước/sau theo seller, slicer và đối soát DAX vs SQL.
- **Ngoài phạm vi** (data không có): platform revenue/hoa hồng, settlement seller, tồn kho, chi phí UA, funnel/conversion, lý do hủy. Vì vậy GMV và tiền thu **không** phải doanh thu hay lợi nhuận.
