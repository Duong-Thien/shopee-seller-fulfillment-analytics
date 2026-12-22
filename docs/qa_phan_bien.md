# Kịch bản trình bày và câu hỏi phản biện

> Data synthetic. Số lấy từ `Dan_Shopee_mart` (dbt) và `docs/findings.md`. Thứ tự theo deck 8 slide (bối cảnh → dữ liệu → 3 phát hiện → action → giới hạn). Nếu deck đổi thứ tự thì giữ nội dung, đổi số slide.

## 1. Kịch bản 7–10 phút

| Slide | Thời gian | Ý chính (nói) | Bằng chứng trên màn hình |
|---|---|---|---|
| 1. Tiêu đề | 0:30 | Đây là data **mô phỏng**, kỳ H1 2026, snapshot 01/07 00:00. Câu hỏi chung: cái gì làm giảm chất lượng giao hàng, và nên xử lý gì trước. | Dòng "Synthetic simulated data" |
| 2. Bối cảnh và câu hỏi | 1:00 | 3 người dùng (Operations, Seller Management, Commercial), 4 quyết định có thể đổi sau phân tích, 9 câu hỏi. | `docs/de_cuong.md` |
| 3. Dữ liệu và cách làm | 1:00 | 9 CSV → BigQuery → dbt (staging → marts → 21 bảng phân tích, 167 test) → Power BI sinh bằng code. Grain: 1 dòng = 1 đơn con của 1 seller; payment và item gom về đơn trước khi join. KPI đối soát DAX = SQL. | Sơ đồ pipeline, `docs/model.md` |
| 4. Headline | 1:30 | 5.041 đơn trễ (late rate 10,6%). Hai thay đổi tránh được **73%**: Carrier_B khỏi BD/CT và SLA nội tỉnh 4 ngày. Phương án "10 seller + 3 tuyến" chỉ tránh được 21%. | Chart nguyên nhân trễ, so sánh 2 kịch bản |
| 5. Phát hiện 1: SLA nội tỉnh | 1:15 | 62% đơn trễ là nội tỉnh. Transit nội tỉnh và liên tỉnh như nhau (median ~50h), nhưng lời hứa là 3 ngày vs 5 ngày. Nếu hứa 4 ngày thì late rate nội tỉnh 37,5% → 9,6%, toàn sàn 10,6% → 6,1%. Đánh đổi: có thể giảm conversion; data không đo được. | Chart SLA, heatmap |
| 6. Phát hiện 2: Carrier_B | 1:00 | Từ 01/04, Carrier_B tới Binh Duong/Can Tho trễ 93% (trước 6–7%); transit median 49h → 145h. Hãng khác trên cùng tuyến vẫn ~10%. Lỗi ở hãng, không ở seller. | Weekly late rate theo carrier |
| 7. Phát hiện 3: seller | 1:15 | 18 seller **gãy cùng ngày 01/04**: median bàn giao ~13h → ~58h, late rate 5–7% → 46–47%. Trước đó họ như mọi seller. Tier và fulfillment model không giải thích trễ (10,5–10,8%). Chọn 10 seller theo đơn trễ tránh được, có CI Wilson và ngưỡng 200 đơn. | Trang Seller |
| 8. Action và giới hạn | 1:30 | 5 action, mỗi action có người phụ trách, baseline, cửa sổ đo, guardrail. Giới hạn: data synthetic (nhóm "Other" = 0), tương quan ≠ nhân quả, không có funnel, hoa hồng, lý do hủy. | Trang Action |

Tổng ~9 phút, còn ~1 phút cho câu hỏi đầu tiên.

## 2. Những chỗ phân tích có thể sai và cách đã chặn

| # | Rủi ro | Nếu không chặn thì sai thế nào | Đã chặn bằng |
|---|---|---|---|
| 1 | **Thứ tự ưu tiên khi gán nhóm nguyên nhân** | Một đơn trễ có thể thỏa nhiều nguyên nhân; đếm trùng làm tổng > 100%, hoặc đổi thứ tự thì tỷ lệ từng nhóm đổi | Mỗi đơn vào **đúng 1 nhóm** theo thứ tự a → e (test tổng = 5.041). Các kịch bản câu 9 cộng các nhóm loại trừ nhau. Ghi rõ thứ tự trong Glossary; nói rõ rằng đổi thứ tự sẽ đổi tỷ lệ. |
| 2 | **Censor cuối kỳ** | Đơn tháng 6 chưa giao xong làm late rate tháng 6 thấp giả; khách mua cuối kỳ chưa đủ 30 ngày nên repeat thấp giả | Overdue backlog (in_transit quá hạn tại snapshot) **tính là trễ**; in_transit chưa tới hạn không vào mẫu số. Repeat chỉ tính khách first delivered + 30 ngày ≤ snapshot (9.706 khách). |
| 3 | **Fan-out khi join** | Join đơn × item × payment rồi SUM thì tiền bị nhân lên | `fct_orders` = order_360: gom payments/items về 1 dòng/đơn trước. Test `recon_fct_orders_vs_raw` (Σ gross, discount, due = raw); Σ item = Σ order, 0 đơn lệch. |
| 4 | **Xếp hạng trên mẫu nhỏ** | Seller 5 đơn trễ 2 đơn = 40% đứng đầu bảng vì nhiễu | Ngưỡng ≥ 200 đơn delivered (mọi seller có ≥ 269). Wilson CI 95%: chỉ gắn cờ khi cận dưới > mức chung. Xếp hạng theo **số** đơn trễ tránh được, không theo tỷ lệ. |
| 5 | **Rating vs trễ là tương quan** | Kết luận "giao trễ làm rating giảm 1,5★" là nhân quả, trong khi trễ tập trung ở nội tỉnh, campaign, seller chậm | Kiểm trong từng category, nhóm seller, loại tuyến: chênh vẫn 1,4–1,8★, nên không do cơ cấu đó. Vẫn chỉ gọi là liên hệ quan sát (có thể còn biến ẩn). |
| 6 | **SLA mô phỏng giả định transit không đổi** | Nếu hứa 4 ngày, hãng có thể giao chậm lại ("Parkinson"), khách có thể bỏ đơn | Nói rõ đây là mô phỏng trên lead time hiện tại. Đề xuất A/B test 1–2 thành phố, guardrail là conversion và đơn/ngày. |
| 7 | **Hai đường lọc seller → items** | Bật cả seller → products → items và seller → orders → items thì lọc mơ hồ, số theo seller sai | Chỉ giữ một đường (seller từ đơn); `dim_product.seller_id` chỉ là thuộc tính. |
| 8 | **Phân vị gần đúng** | `APPROX_QUANTILES` cho số khác nhau giữa các lần build | Dùng `percentile_cont` (chính xác, tất định). |

## 3. Trả lời ngắn

**Grain của từng fact**
- `fct_orders`: 1 đơn con của 1 seller (50.000). Không phải giỏ nhiều seller: gom theo khách cùng phút chỉ ra 1 nhóm.
- `fct_order_items`: 1 dòng SKU trong đơn (99.569).
- `fct_payments`: 1 lần charge hoặc refund (55.900); chỉ success tác động tiền.
- `ana_*`: theo từng bảng, ví dụ seller × tháng, tuần × carrier, tuyến.

**14 KPI** (tử / mẫu · phạm vi)
1. Orders placed: số đơn, mọi trạng thái · ngày đặt.
2. Delivered orders: đơn `delivered` · ngày đặt (cohort).
3. Delivered GMV: Σ gross trước giảm giá trên đơn delivered · không phải doanh thu nền tảng.
4. Net merchandise: Σ (gross − discount) trên đơn delivered · chưa trừ refund.
5. Delivered AOV: net merchandise / delivered orders · BLANK nếu mẫu 0.
6. Cancellation rate: cancelled / orders placed · cohort đặt, tháng cuối chưa ổn định.
7. On-time delivery rate: giao ≤ promised / delivered · **ngày giao**, không gồm in_transit.
8. Overdue backlog: in_transit có promised < snapshot · as-of 01/07 00:00.
9. Seller processing time: handed_over − confirmed, P50 và P90 · vận đơn đã bàn giao.
10. Transit time: delivered − handed_over, P50 và P90 · vận đơn đã giao.
11. Average review: AVG rating và số review · chỉ đơn có review (thiếu ≠ 0).
12. Net captured cash: Σ charge success − Σ refund success · ngày thanh toán, không phải lợi nhuận.
13. Shipping funding gap: Σ shipping_cost − (fee − subsidy) · đơn đã bàn giao, chỉ phần ship.
14. 30-day repeat rate: khách có đơn không hủy trong (t0, t0 + 30 ngày] / khách đủ 30 ngày quan sát · t0 = lần giao đầu tiên.

**Join tránh nhân tiền**: aggregate về cấp đơn (`int_order_payments`, `int_order_items`) rồi mới join 1:1 vào đơn. Trong Power BI không join fact với fact; mỗi fact tự mang khóa dim.

**Vì sao kết luận A < B** (A = 10 seller + 3 tuyến, 1.065 đơn = 21%; B = Carrier_B khỏi BD/CT + SLA nội tỉnh 4 ngày, 3.658 đơn = 73%)
- Hai kịch bản đếm trên cùng 5.041 đơn trễ, dùng cùng các nhóm nguyên nhân loại trừ nhau, nên so trực tiếp được.
- B nhắm vào hai nguyên nhân lớn nhất (42% + 30%). A bị giới hạn ở 10 seller (nhóm c chỉ có 965 đơn) và 3 tuyến, mỗi tuyến chỉ có một phần của nhóm a.
- Kết quả bền với lựa chọn chi tiết: dù A lấy cả 18 seller và mọi tuyến BD/CT thì vẫn ≤ nhóm a + c (2.495, 49,5%) < B.
- Điều có thể làm đảo kết luận: nếu SLA 4 ngày làm mất conversion lớn, hoặc Carrier_B có hợp đồng không thể chuyển đơn. Cả hai đều cần data ngoài bộ này.
