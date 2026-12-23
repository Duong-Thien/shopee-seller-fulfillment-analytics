# Findings — Shopee Seller Performance & Fulfillment (H1 2026)

> **Synthetic simulated data.** Mọi số tính từ `Dan_Shopee_mart` (dbt, 167 test pass) bằng các model dbt `dbt/models/marts/analysis/` (bảng `ana_*`; median/P90 = `percentile_cont`, chính xác).
> Kỳ 01/01–30/06/2026, snapshot 01/07/2026 00:00. Các liên hệ là **quan sát**, không khẳng định nhân quả.
> Cập nhật 18/12/2026.

> **Headline: hai thay đổi tránh được 73% số đơn trễ** (3.658 / 5.041): chuyển Carrier_B khỏi các tuyến tới Binh Duong/Can Tho, và đặt SLA nội tỉnh 4 ngày. Riêng SLA nội tỉnh 3 → 4 ngày đưa late rate chung từ **10,6% xuống 6,1%**.

**Định nghĩa dùng xuyên suốt**
- *Late rate (KPI chính)* = đơn delivered có `delivered_at > promised_at` / đơn delivered. Toàn kỳ: **10,62%** (4.985 / 46.918).
- *Đơn trễ theo cohort đặt* (dùng cho xu hướng tuần/tháng đặt và phân rã nguyên nhân): đơn đã giao trễ + overdue backlog (in_transit quá hạn tại snapshot, tính là trễ) = **5.041** đơn.
- *Trễ có thể tránh được — dùng để xếp hạng seller/tuyến* (counterfactual trên từng đơn trễ):
  - **seller-avoidable**: nếu seller xử lý bằng median toàn sàn (13,5h) thì kịp hạn;
  - **carrier-avoidable**: nếu transit không vượt P90 của vận hành bình thường (Q1, ngày thường: 65h) thì kịp hạn.

---

## Phân rã nguyên nhân trễ (chart chính trang Executive)

Mỗi đơn trễ (5.041, gồm backlog) được gán vào **đúng 1 nhóm**, xét theo thứ tự ưu tiên (`ana_late_root_cause`):

| # | Nhóm | Điều kiện | Đơn trễ | % |
|---|---|---|---|---|
| a | Carrier_B → Binh Duong/Can Tho | carrier = Carrier_B, tỉnh nhận BD/CT, đặt từ 01/04 | **1.530** | 30,4% |
| b | SLA nội tỉnh 3 ngày | nội tỉnh, sẽ đúng hạn nếu SLA = 4 ngày | **2.128** | 42,2% |
| c | Seller chậm | thuộc 18 seller chậm và processing > P90 chung (21,2h) | **965** | 19,1% |
| d | Ngày campaign | đặt trong ngày shopping event | **418** | 8,3% |
| e | Còn lại | — | **0** | 0% |


---

## 5 headline

### H2 — 62% đơn trễ là đơn nội tỉnh; đổi SLA nội tỉnh từ 3 lên 4 ngày giảm 2.123 đơn trễ (late rate chung 10,6% → 6,1%)
**Bằng chứng** (`ana_sla_simulation`, KPI chính trên đơn delivered)
- 3.108 / 4.985 đơn trễ (**62,3%**) là đơn nội tỉnh, trong khi nội tỉnh chỉ chiếm 17% số vận đơn.
- Late rate nội tỉnh 37,4% vs liên tỉnh 1,6% (loại phần gãy của Carrier_B). Transit hai nhóm như nhau: median **49,7h vs 49,8h**, P90 72,0h vs 72,6h. Thời gian xử lý cũng như nhau: 13,8h vs 13,5h.
- SLA cam kết: nội tỉnh đúng **3 ngày**, liên tỉnh đúng **5 ngày** cho mọi đơn (QA `qa_03`). Lead time P90 nội tỉnh là 95,1h (≈ 4,0 ngày), vượt hạn 72h.
- Mô phỏng SLA nội tỉnh **4 ngày**, giữ nguyên mọi thứ khác: số đơn trễ giảm **2.123** (4.985 → 2.862), **late rate chung 10,62% → 6,10%**. Late rate nội tỉnh còn 9,3% (loại phần gãy Carrier_B).
- **Trade-off**: hứa giao lâu hơn có thể làm giảm conversion lúc khách đặt hàng. Data này không có lượt xem hay giỏ hàng bị bỏ nên **không đo được** tác động đó. Con số trên chỉ là phần trễ giảm được, không phải lợi ích ròng.

**Đề xuất**: A/B test SLA nội tỉnh 4 ngày ở 1–2 thành phố, đo cả late rate lẫn conversion. Nếu Commercial muốn giữ cam kết 3 ngày thì phải rút ngắn transit nội tỉnh, vì hiện transit nội tỉnh không nhanh hơn liên tỉnh.
**Cách đo**: late rate nội tỉnh (nhóm test vs nhóm đối chứng), tỷ lệ 1–2 sao của đơn nội tỉnh, conversion (cần thêm data funnel).

### H1 — Carrier_B gãy từ 01/04: đơn giao tới Binh Duong và Can Tho trễ 93%, so với 6–7% trước đó
**Bằng chứng**
- Late rate tuần của Carrier_B (cohort đặt): 3–5% ở tuần thường T1–T3 → **34–42%** từ tuần 30/03. Carrier_A và SPX ở tuần thường chỉ lên ~6–10% (`ana_carrier_weekly`).
- Trên cùng tuyến, Carrier_B trước 01/04 so với từ tuần 30/03 (cohort đặt, gồm backlog): tới **Binh Duong 5,9% → 93,8%**, tới **Can Tho 6,8% → 93,3%**. Tính đúng từ 01/04 thì là 94,6% và 95,3%; số 93% dùng trong slide là ước lượng thận trọng. Các tỉnh khác: 3,5–6,8% → 7–12%, ngang Carrier_A trên cùng tỉnh (`ana_carrier_route_month`).
- Ngày gãy: đơn đặt ngày 31/03 trễ 0%, ngày 01/04 trễ 90%, từ 03/04 trễ 100%. Transit median trên các tuyến này tăng từ **49h lên 145h**, còn thời gian seller xử lý không đổi. Vậy vấn đề nằm ở hãng vận chuyển, không ở seller.
- Nhóm (a) trong phân rã: **1.530 đơn trễ (30%)**.

**Đề xuất**: chuyển ngay đơn tới Binh Duong/Can Tho khỏi Carrier_B (sang SPX/Carrier_A, hai hãng đang trễ ~10% trên cùng tuyến). Mở incident với Carrier_B về hub BD/CT từ 01/04.
**Cách đo**: late rate tuần theo carrier × tỉnh nhận. Mục tiêu: về dưới 12%, tức mức của hãng khác trên cùng tuyến, trong 2 tuần. Theo dõi transit P90 của Carrier_B tới BD/CT.

### H3 — Từ 01/04, 18 seller (11% đơn delivered) xử lý chậm gấp ~4 lần (median ~13h → ~58h) và trễ 46–47%; trước đó họ như mọi seller khác
**Bằng chứng** (`ana_seller_scorecard`)
- **Điểm gãy 01/04, cùng ngày cho cả 18 seller**: median xử lý (bàn giao − xác nhận) từng seller là 12,2–14,1h ở Jan–Mar và 56,7–60,0h từ 01/04 (theo ngày: 31/03 12,1h → 01/04 54,7h). 132 seller còn lại giữ 12,9–13,1h suốt kỳ.
- Tính cả kỳ, median của 18 seller là 19,5–39,7h, còn 132 seller khác ở 11,9–14,2h. Khoảng trống 14,2–19,5h chỉ là hệ quả của việc gộp hai nửa kỳ, không phải hai nhóm seller khác nhau từ đầu.
- Late rate cả kỳ: **26,2%** vs **8,7%**. Đúng 18 seller này có cận dưới CI Wilson 95% của late rate cao hơn mức chung 10,6%; không có seller nào khác như vậy.
- Mọi seller đều có ≥ 269 đơn delivered nên đều đạt ngưỡng 200. Đây không phải nhiễu do mẫu nhỏ.
- Nhóm (c) trong phân rã: **965 đơn trễ (19%)**.
- **Trước/sau (bổ sung 23/12, `ana_seller_month`, `ana_seller_scorecard.late_rate_jan_mar/apr_jun`)**: 18 seller này **không chậm từ đầu kỳ**. Jan–Mar: median xử lý 13,2–13,5h/tháng, late rate 5,0–6,7%, ngang nhóm còn lại (12,9–13,1h; 5,4–5,9%). Từ tháng 4: median **~58h**, late rate **45,7–47,4%** (nhóm còn lại 11,0–12,0%, phần tăng chủ yếu do Carrier_B). Điểm gãy trùng ngày với Carrier_B (01/04). Top 10 seller: 3–9% trễ ở Jan–Mar, 44–53% ở Apr–Jun. Câu cần hỏi seller: điều gì đổi từ tháng 4 (kho, nhân sự, quy trình)?
- **Tier và fulfillment model không giải thích trễ**: mall 10,7% · preferred 10,8% · standard 10,5%; inhouse 10,6% = partner warehouse 10,6%. Các ô tier × fulfillment lệch 8,9–12,4% theo tỷ lệ seller chậm trong ô; bỏ 18 seller chậm thì mọi ô còn 8,3–9,6%.

**Đề xuất**: xem câu 9.
**Cách đo**: P50/P90 processing_hours theo seller, theo tuần; so với mức Jan–Mar của chính seller đó (~13h).

### H4 — Ngày campaign có số đơn/ngày gấp 2,9 lần nhưng trễ gấp 2,6 lần trong cùng tháng, cùng carrier, cùng loại tuyến; nguyên nhân là transit +24h
**Bằng chứng** (`ana_campaign_month`, `ana_campaign_late`)
- Số đơn/ngày: **670** (campaign) vs **233** (ngày thường); trong từng tháng gấp 2,86–2,91 lần.
- Late rate (loại phần gãy của Carrier_B): **14,5%** vs **5,6%**. Trong mỗi ô carrier × loại tuyến, campaign trễ gấp 2,3–2,8 lần; ví dụ SPX nội tỉnh 72,7% vs 28,5%.
- Seller xử lý không chậm hơn khi campaign (median 13,6h vs 13,5h). Transit median tăng từ **44h lên 68–69h** ở cả 3 hãng.
- Tỷ lệ hủy cao hơn ở cả 6 tháng: tính chung **6,3%** vs **4,3%**. Cơ cấu ngành hàng gần như giống nhau (Electronics 19–21%), nên chênh lệch không do mix ngành.
- Trợ giá ship campaign 237 triệu; shipping funding gap campaign 250 triệu, so với 92 triệu cho 163 ngày thường.
- Nhóm (d) trong phân rã chỉ có **418 đơn (8%)**, vì phần lớn đơn trễ ngày campaign đã được xếp vào nhóm SLA nội tỉnh hoặc seller chậm, là các nhóm có ưu tiên cao hơn.

**Đề xuất**: chốt năng lực với các hãng trước mỗi đợt X.X (dự báo khoảng 3 lần số đơn ngày thường). Với đơn đặt trong ngày campaign, cộng thêm 1 ngày vào promised_at.
**Cách đo**: late rate campaign / ngày thường cùng tháng (mục tiêu < 1,5 lần), transit P50 ngày campaign, tỷ lệ hủy campaign.

### H5 — Đơn giao trễ có rating trung bình 2,9 so với 4,4; tỷ lệ 1–2 sao 27,5% so với 0,15%
**Bằng chứng** (`ana_rating_by_late`, mẫu số = đơn có review)
- 3.522 review đơn trễ: TB **2,88**, 1–2 sao **27,5%**, 5 sao 0,5%. 29.818 review đơn đúng hạn: TB **4,42**, 1–2 sao **0,15%**, 5 sao 49%.
- Tỷ lệ phản hồi như nhau (70,7% vs 71,1%), nên chênh lệch không do khác biệt ai chịu viết review.
- Mức chênh gần như giống nhau ở cả 5 ngành hàng (2,85–2,91 vs 4,42–4,43). Rating **không giảm thêm** khi trễ nhiều ngày hơn (2,89 khi trễ < 1 ngày, 3,0 khi trễ ≥ 5 ngày). Có vẻ data mô phỏng gán rating theo cờ trễ, nên không suy ra được "trễ thêm 1 ngày mất bao nhiêu điểm".
- **Chỉ là liên hệ quan sát.** Đơn trễ tập trung ở nội tỉnh, ngày campaign, Carrier_B và seller chậm, nên các yếu tố này có thể cùng ảnh hưởng tới rating.

**Đề xuất**: dùng tỷ lệ 1–2 sao làm KPI đi kèm khi đánh giá các hành động ở H2, H1, H3.
**Cách đo**: tỷ lệ 1–2 sao trên đơn có review, theo nhóm được xử lý vs nhóm đối chứng.

---

## Các câu còn lại trong brief

**Câu 1: Xu hướng tháng.** Số đơn đặt tăng **+18%** từ T1 đến T6 (7.662 → 9.074), trong khi AOV delivered gần như không đổi (3,55–3,59 triệu). **Tăng trưởng đến từ số đơn, không từ giá trị/đơn.** Delivered GMV tháng 6 thấp hơn (28,9 tỷ) vì còn 713 đơn chưa hoàn tất tại snapshot (cohort chưa đủ thời gian). Tỷ lệ hủy tăng từ ~4,1% (Q1) lên ~5,3% (Q2); cần kiểm tiếp liên hệ với H1 (chưa kết luận).

**Câu 7: Đối soát tiền** (`ana_cash_reconciliation`, tỷ VND)

| Trạng thái | Gross | Net merch. | Khách phải trả | Thu (charge OK) | Hoàn: hủy | Hoàn: trả hàng | Net captured | Chưa thu |
|---|---|---|---|---|---|---|---|---|
| delivered | 172,49 | 167,22 | 168,39 | 168,39 | 0 | 1,43 | 166,96 | 0 |
| cancelled | 8,63 | 8,32 | 8,38 | 5,73 | 5,73 | 0 | 0 | 2,65 (chưa trả) |
| shipped | 1,89 | 1,86 | 1,87 | 1,38 | 0 | 0 | 1,38 | 0,49 (COD) |
| processing | 0,71 | 0,70 | 0,71 | 0,46 | 0 | 0 | 0,46 | 0,25 |
| **Tổng** | **183,72** | **178,10** | **179,35** | **175,96** | **5,73** | **1,43** | **168,80** | **3,39** |

Đơn cancelled đã thu tiền được hoàn đủ 100%. Charge failed (3.834 lần, 13,7 tỷ) không cộng vào tiền thu. Net captured cash không phải doanh thu hay lợi nhuận của nền tảng.

**Câu 8: Khách mua lại.** Repeat 30 ngày (t0 = lần giao đầu, đơn sau không bị hủy) = **41,6%** (4.041 / 9.706 khách đủ 30 ngày quan sát; cohort T6 bị loại vì chưa đủ thời gian). Theo cohort: T1 50% → T2 41% → T3–T5 30–32%. Cohort T1 cao hơn có thể vì data không có lịch sử trước kỳ: khách mua thường xuyên đều rơi vào cohort "lần giao đầu" tháng 1. Khách có ≥ 2 đơn delivered chiếm 76% khách và **94,6% delivered GMV** (163,1 / 172,5 tỷ).

---

## Câu 9: Nếu chỉ xử lý được 10 seller và 3 tuyến

**Tiêu chí chọn**: xếp hạng theo **số đơn trễ có thể tránh được** (counterfactual seller-/carrier-avoidable), không theo tỷ lệ. Chỉ xét seller/tuyến có ≥ 200 đơn delivered. Kèm CI Wilson để chắc chắn late rate cao không phải do nhiễu.

### Đáp án theo đề

**10 seller** (`ana_seller_scorecard.is_selected`): SEL0000004, 008, 009, 001, 017, 012, 003, 018, 015, 002.
- Cả 10 đều thuộc nhóm xử lý chậm (median 21–40h). Late rate 24–30%, cận dưới CI ≥ 19%, đều cao hơn mức chung 10,6%. Rating TB 3,83, so với 4,31 ở nhóm seller bình thường.
- Hành động: SLA xử lý ≤ 24h kèm cảnh báo tự động; với seller dùng partner warehouse thì làm việc với kho. 8 seller còn lại trong nhóm 18 là danh sách chờ.

**3 tuyến** (`ana_route_scorecard.is_selected`): **Ha Noi → Binh Duong**, **Ha Noi → Can Tho**, **Can Tho → Binh Duong**.
- Cả 3 tuyến đều do Carrier_B gây ra (448 / 452 đơn carrier-avoidable). Hành động: chuyển volume Carrier_B trên 3 tuyến sang SPX/Carrier_A.

**Tổng đơn trễ tránh được** (đếm theo nhóm nguyên nhân loại trừ nhau, nên cộng không bị trùng; `ana_q9_scenarios`):

| Thành phần | Đơn trễ | % trên 5.041 |
|---|---|---|
| 10 seller (nhóm c của họ) | 578 | 11,5% |
| 3 tuyến (nhóm a trên 3 tuyến) | 487 | 9,7% |
| **Tổng đáp án theo đề** | **1.065** | **21,1%** |

### Khuyến nghị thực tế (ngoài khung "10 + 3")

| Thành phần | Đơn trễ | % trên 5.041 |
|---|---|---|
| Carrier_B → **mọi** tuyến tới BD/CT (nhóm a) | 1.530 | 30,4% |
| SLA nội tỉnh 3 → 4 ngày (nhóm b) | 2.128 | 42,2% |
| **Tổng khuyến nghị thực tế** | **3.658** | **72,6%** |

Hai hành động này là quyết định ở cấp hãng vận chuyển và cấp chính sách: số đơn trễ tránh được gấp ~3,4 lần đáp án "10 seller + 3 tuyến", và không cần làm việc với từng seller. 10 seller vẫn nên xử lý song song (thêm 578 đơn). Khi đó tổng là 4.236 đơn (84%), không trùng nhau. Riêng SLA có trade-off conversion (xem H2).

**Đo kết quả sau thay đổi** (4 tuần sau khi triển khai, so với 4 tuần trước, kèm nhóm đối chứng):

| Hành động | KPI chính | Nhóm đối chứng | Ngưỡng thành công |
|---|---|---|---|
| 10 seller | P90 processing_hours; late rate của seller | 8 seller chậm chưa xử lý (difference-in-differences) | P90 ≤ 24h; late rate ≤ 12% |
| 3 tuyến / Carrier_B BD/CT | Late rate theo carrier × tỉnh nhận; transit P90 | Hãng khác trên cùng tuyến | Late rate ≤ 12% |
| SLA nội tỉnh 4 ngày | Late rate nội tỉnh; conversion | Thành phố chưa đổi SLA (A/B) | Late rate nội tỉnh ≤ 10%, conversion không giảm có ý nghĩa |
| Kèm theo | Tỷ lệ 1–2 sao; tỷ lệ hủy | như trên | 1–2 sao giảm về mức nhóm đúng hạn |

Mỗi seller/tuyến cần đủ ~200 đơn trong cửa sổ đo; nếu chưa đủ thì kéo dài thời gian đo.

---

## Số lệch so với phát hiện sơ bộ (pandas trên CSV raw)

| # | Sơ bộ | Tái lập từ mart | Giải thích |
|---|---|---|---|
| H1 | "Vỡ từ tuần 30/03" | Ngày gãy chính xác **01/04** (đơn ngày 31/03: 0% trễ; ngày 01/04: 90%) | Nằm trong tuần 30/03, nên hai cách nói khớp nhau |
| H4 | ~276 đơn/ngày → 600–740, ×2,5 | **233** đơn/ngày thường → **584–740**, **×2,9** | 276 là trung bình mọi ngày (gồm cả ngày campaign); đúng phải so với ngày thường |
| H4 | Hủy 6,3% vs 4,2% | 6,28% vs 4,25% | Khớp (làm tròn) |
| H5 | 1–2 sao 19% vs 0,1% | **27,5% vs 0,15%** | Sơ bộ chia cho mọi đơn delivered (gồm đơn không review); đúng phải chia cho đơn có review. 27,5% × 70,7% ≈ 19,4% |
| H2, H3 | — | Khớp | — |

---

## Giới hạn

- **Data synthetic.** Trong phân rã nguyên nhân, nhóm (e) "Còn lại" = 0. Kiểm chéo cho thấy mọi đơn trễ ngoài (a), (b) đều là đơn ngày campaign, hoặc của seller chậm có processing > P90; tức simulator sinh đơn trễ từ đúng 4 cơ chế này. Với data thật sẽ luôn có phần dư, và thứ tự ưu tiên khi gán nhóm sẽ ảnh hưởng kết quả. Vì vậy **không** dùng "4 nguyên nhân giải thích toàn bộ" làm kết luận.
- Tương quan ≠ nhân quả (rating vs giao trễ). Tác động của SLA dài hơn lên conversion không đo được, vì không có data funnel.
- Không có data hoa hồng, tồn kho, chi phí UA, settlement: GMV và net captured cash không phải doanh thu hay lợi nhuận của nền tảng.
- Cohort cuối kỳ chưa đủ thời gian: còn 713 đơn mở tại snapshot; repeat 30 ngày đã loại khách chưa đủ 30 ngày quan sát.
