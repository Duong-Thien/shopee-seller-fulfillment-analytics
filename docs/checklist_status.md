# Đối chiếu checklist mentor (cập nhật 23/12/2026)

Ký hiệu: ✅ đạt · 🟡 một phần · ⬜ chưa làm. Minh chứng là đường dẫn trong repo.

## Còn lại: chỉ Thiên làm được

Mọi mục còn lại đều ✅, trừ 3 mục cần Thiên hoặc mentor:

1. **1.6 Mentor review đề cương**: gửi `docs/de_cuong.md` cùng bản v1 (đã ghi chú trong đề cương).
2. **14.4 Luyện trình bày 7–10 phút**: theo kịch bản `docs/qa_phan_bien.md`, tự bấm giờ, trả lời được grain, KPI, join, A < B mà không nhìn tài liệu.
3. **15.x CV**: chốt bullet trong `docs/cv_bullets.md` sau khi mentor review.

Việc kỹ thuật: xong hết. PDF slide và dashboard (8 trang mỗi file) ở `docs/`, ảnh 8 trang trong README, dbt docs trên GitHub Pages.

## Chi tiết

| # | Hạng mục | Trạng thái | Minh chứng / ghi chú |
|---|---|---|---|
| 1.1–1.3 | Mục tiêu, ≥3 quyết định, 6–9 câu hỏi | ✅ | `docs/de_cuong.md` (4 quyết định, 9 câu × nguồn × mẫu số) |
| 1.4 | Kỳ, snapshot, timezone | ✅ | README, Glossary; `DATETIME` giờ VN |
| 1.5 | Ghi synthetic | ✅ | README, footer mọi trang dashboard, slide |
| 1.6 | Mentor review đề cương | 🟡 | Việc của Thiên: gộp vào review bản v1, gửi kèm `docs/de_cuong.md` |
| 2.1–2.6 | Grain, dictionary, PK/FK, dim/fact, đơn vị | ✅ | `dbt/models/staging/_sources.yml` (unique, not_null, relationships), README mục Architecture |
| 2.7 | Vẽ lại model | ✅ | `docs/model.md`: erDiagram, đường lọc, role-playing date |
| 3.1–3.7 | Số dòng, PK, missing, orphan, range, thứ tự thời gian, join | ✅ | `dbt/analyses/qa_01…07`, `dbt/tests/`, 167 test pass |
| 3.8 | Báo cáo chất lượng data | ✅ | `docs/data_quality_report.md` |
| 4.1–4.8 | Giữ raw, type, null, mapping, đối soát sau cleaning, script chạy lại | ✅ | `python/01_load_raw.py`, `mappings/value_mapping.csv`, `dbt/tests/recon_*` |
| 5.1–5.4 | Star schema, DimDate, filter một chiều, aggregate fact | ✅ | `pbi/…/relationships.tmdl` (16 quan hệ một chiều: 12 của star + 4 nối `ana_carrier_weekly` / `ana_carrier_route_month` với `dim_carrier`, `dim_date`), `fct_orders` = order_360 |
| 5.5 | Slicer đúng 5 tình huống | ✅ | Slicer Order month + Carrier trên Fulfillment; 5 tình huống DAX = SQL, `docs/kpi_reconciliation.md` mục 3 |
| 5.6 | Ẩn key, measure có folder | ✅ | `_Measures` 36 measure, display folder |
| 6.1–6.14 | 14 KPI | ✅ | `_Measures.tmdl`, Glossary; mẫu số đã chốt ở checkpoint 1 |
| 7.1–7.6 | Xu hướng, gross/net, AOV, campaign, 2 insight | ✅ | Trang Executive, Campaign & cash |
| 8.2, 8.3, 8.6 | Xếp seller, ngưỡng mẫu, danh sách ưu tiên | ✅ | Trang Seller (Wilson CI, ngưỡng 200 đơn) |
| 8.1, 8.4, 8.5 | Seller-month, trước/sau, tier/fulfillment | ✅ | `ana_seller_month`; trang Seller: Late Jan–Mar / Apr–Jun trong top 10 (18 seller gãy ngày 01/04: median ~13h → ~58h), matrix tier × fulfillment (mall 10,7 · preferred 10,8 · standard 10,5%; inhouse = partner 10,6%) |
| 9.4 | Repeat 30 ngày cohort đủ quan sát | ✅ | 41,6% (4.041 / 9.706) |
| 9.6 | Không tính platform revenue | ✅ | README Limitations; phụ đề trang Commercial; `ana_commercial_checks` |
| 9.1–9.3, 9.5 | Category, chiết khấu, trợ giá, khách nhiều đơn | ✅ | Trang Commercial & customer: `ana_category_mix`, `ana_campaign_promo` (8% + ~19,7k/đơn mọi campaign), `ana_customer_orders` (24% khách 6+ đơn = 61% đơn), luật gom giỏ (1 nhóm) |
| 10.1–10.5 | Processing/transit, P50/P90, carrier × tuyến × tháng, backlog, review theo trễ | ✅ | Trang Fulfillment; `ana_rating_by_late` |
| 10.6 | Confounding | ✅ | `ana_rating_confounding`: trễ thấp hơn 1,4–1,8★ trong mọi category, nhóm seller, loại tuyến (trang Commercial) |
| 11.1 | Đối soát cash/refund | ✅ | Bảng đối soát, trang Campaign & cash |
| 11.2 | Item total vs order total | ✅ | Bảng kiểm tra trang Commercial: Σ items = Σ orders, 0 đơn lệch; test `recon_analysis_vs_fct` |
| 11.3–11.6 | Phạm vi ảnh hưởng, cơ cấu tuyến, giới hạn, dữ liệu cần thêm | ✅ | Root-cause split, heatmap, Glossary Limitations |
| 12.1, 12.5 | Trang Action, KPI theo dõi có baseline/cửa sổ/guardrail | ✅ | Trang Action (5 action: người phụ trách, baseline, cửa sổ đo, guardrail) |
| 12.2–12.4, 12.6 | Số liệu → vấn đề → action, ưu tiên theo tác động, bằng chứng vs giả thuyết | ✅ | Executive, slide 4–8 |
| 13.1–13.4, 13.7 | Overview → detail, chart đúng mục đích, màu, đơn vị | ✅ | 8 trang (ảnh `docs/img/01…08`), theme riêng, tiêu đề là kết luận |
| 13.5–13.6 | Slicer, trường hợp không có data | ✅ | Slicer không trùng nghĩa (cả trang = tháng đặt), ghi rõ visual không bị lọc; reset = S1; BLANK thay vì 0 giả |
| 13.8 | Đối soát ≥5 KPI | ✅ | `docs/kpi_reconciliation.md`: 6 KPI × 3 phạm vi, DAX = SQL |
| 14.1–14.3 | 6–8 slide, bằng chứng, synthetic trang đầu | ✅ | `docs/Shopee_slides.pdf` (8 trang); dashboard export `docs/Shopee_dashboard.pdf` |
| 14.5 | Câu hỏi phản biện | ✅ | `docs/qa_phan_bien.md`: 8 rủi ro phân tích và cách chặn, trả lời ngắn (grain, 14 KPI, join, A < B) |
| 14.4 | Luyện trình bày 7–10 phút | 🟡 | Việc của Thiên; kịch bản 8 slide ~9 phút trong `docs/qa_phan_bien.md` |
| 14.6 | Nộp SQL, Python, PBIP, slide chạy lại được | ✅ | Đủ trong repo; 21 bảng `ana_*` là model dbt (`dbt/models/marts/analysis/`), `dbt build` tạo lại toàn bộ |
| 15.x | CV, README, link | 🟡 | Việc của Thiên: `docs/cv_bullets.md` (đã cập nhật H3, 8 trang), README (ảnh 8 trang, link PDF, link dbt docs https://duong-thien.github.io/shopee-seller-fulfillment-analytics/), `docs/HOW_TO_REVIEW.md`; chờ mentor review |
