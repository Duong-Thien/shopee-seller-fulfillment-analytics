# Đối chiếu checklist mentor (cập nhật 22/12/2026)

Ký hiệu: ✅ đạt · 🟡 một phần · ⬜ chưa làm. Minh chứng là đường dẫn trong repo.

## Còn thiếu, xếp theo mức ảnh hưởng

1. **Trang Action riêng trong dashboard** (12.1, 12.5): mỗi action có vấn đề, đối tượng, người phụ trách, baseline, cửa sổ đo, guardrail.
2. **Bảng đối soát ≥ 5 KPI giữa DAX và SQL cùng filter** (13.8). Mới có test đối soát tổng ở dbt.
3. **Slicer và kiểm tra 5 tình huống lọc** (5.5, 13.5). Report hiện không có slicer.
4. **Phân tích Commercial**: category mix, chiết khấu giữa campaign, trợ giá ship, khách nhiều đơn, item total vs order total (9.1–9.5, 11.2).
5. **Seller-month, trước/sau theo seller, tier và fulfillment model** (8.1, 8.4, 8.5).
6. **Confounding theo category và seller cho rating** (10.6).
7. **Sơ đồ model vẽ tay + mô tả đường lọc** (2.7), **đề cương 1 trang** (1.1–1.3), **mentor review đề cương** (1.6: chủ động gộp vào lần review v1).

## Chi tiết

| # | Hạng mục | Trạng thái | Minh chứng / ghi chú |
|---|---|---|---|
| 1.1–1.3 | Mục tiêu, ≥3 quyết định, 6–9 câu hỏi | 🟡 | `docs/findings.md` trả lời 9 câu; chưa có đề cương 1 trang riêng |
| 1.4 | Kỳ, snapshot, timezone | ✅ | README, Glossary; `DATETIME` giờ VN |
| 1.5 | Ghi synthetic | ✅ | README, footer mọi trang dashboard, slide |
| 1.6 | Mentor review đề cương | 🟡 | Chủ động gộp vào review bản v1 |
| 2.1–2.6 | Grain, dictionary, PK/FK, dim/fact, đơn vị | ✅ | `dbt/models/staging/_sources.yml` (unique, not_null, relationships), README mục Architecture |
| 2.7 | Vẽ lại model | 🟡 | Mô tả trong README; chưa có sơ đồ riêng |
| 3.1–3.7 | Số dòng, PK, missing, orphan, range, thứ tự thời gian, join | ✅ | `dbt/analyses/qa_01…07`, `dbt/tests/`, 130 test pass |
| 3.8 | Báo cáo chất lượng data | ✅ | `docs/data_quality_report.md` |
| 4.1–4.8 | Giữ raw, type, null, mapping, đối soát sau cleaning, script chạy lại | ✅ | `python/01_load_raw.py`, `mappings/value_mapping.csv`, `dbt/tests/recon_*` |
| 5.1–5.4 | Star schema, DimDate, filter một chiều, aggregate fact | ✅ | `pbi/…/relationships.tmdl` (12 quan hệ), `fct_orders` = order_360 |
| 5.5 | Slicer đúng 5 tình huống | ⬜ | Chưa có slicer |
| 5.6 | Ẩn key, measure có folder | ✅ | `_Measures` 35 measure, display folder |
| 6.1–6.14 | 14 KPI | ✅ | `_Measures.tmdl`, Glossary; mẫu số đã chốt ở checkpoint 1 |
| 7.1–7.6 | Xu hướng, gross/net, AOV, campaign, 2 insight | ✅ | Trang Executive, Campaign & cash |
| 8.2, 8.3, 8.6 | Xếp seller, ngưỡng mẫu, danh sách ưu tiên | ✅ | Trang Seller (Wilson CI, ngưỡng 200 đơn) |
| 8.1, 8.4, 8.5 | Seller-month, trước/sau, tier/fulfillment | ⬜ | Số sơ bộ trên raw: late rate mall 10,7% · preferred 10,8% · standard 10,5%; inhouse 10,6% · partner 10,6%, tức tier và fulfillment model không giải thích được trễ |
| 9.4 | Repeat 30 ngày cohort đủ quan sát | ✅ | 41,6% (4.041 / 9.706) |
| 9.6 | Không tính platform revenue | ✅ | README Limitations |
| 9.1–9.3, 9.5 | Category, chiết khấu, trợ giá, khách nhiều đơn | ⬜ | Trợ giá ship có một phần ở thẻ Shipping funding gap |
| 10.1–10.5 | Processing/transit, P50/P90, carrier × tuyến × tháng, backlog, review theo trễ | ✅ | Trang Fulfillment; `ana_rating_by_late` |
| 10.6 | Confounding | 🟡 | Ghi "association, not causal"; chưa tách theo category/seller |
| 11.1 | Đối soát cash/refund | ✅ | Bảng đối soát, trang Campaign & cash |
| 11.2 | Item total vs order total | 🟡 | `dbt/tests/recon_order_items_vs_raw.sql`; chưa có visual |
| 11.3–11.6 | Phạm vi ảnh hưởng, cơ cấu tuyến, giới hạn, dữ liệu cần thêm | ✅ | Root-cause split, heatmap, Glossary Limitations |
| 12.1, 12.5 | Trang Action, KPI theo dõi có baseline/cửa sổ/guardrail | 🟡 | Có trong slide 8; chưa có trang Action trong dashboard |
| 12.2–12.4, 12.6 | Số liệu → vấn đề → action, ưu tiên theo tác động, bằng chứng vs giả thuyết | ✅ | Executive, slide 4–8 |
| 13.1–13.4, 13.7 | Overview → detail, chart đúng mục đích, màu, đơn vị | ✅ | 6 trang, theme riêng, tiêu đề là kết luận |
| 13.5–13.6 | Slicer, trường hợp không có data | 🟡 | Measure trả BLANK khi mẫu số 0; chưa có slicer |
| 13.8 | Đối soát ≥5 KPI | 🟡 | Test đối soát tổng ở dbt; thiếu bảng DAX vs SQL |
| 14.1–14.3 | 6–8 slide, bằng chứng, synthetic trang đầu | ✅ | Slide deck 8 trang |
| 14.4–14.5 | Luyện trình bày, câu hỏi phản biện | ⬜ | Việc của Thiên |
| 14.6 | Nộp SQL, Python, PBIP, slide chạy lại được | 🟡 | Đủ trong repo; còn chuyển `ana_*` sang dbt |
| 15.x | CV, README, link | 🟡 | `docs/cv_bullets.md`, README; chờ mentor review |
