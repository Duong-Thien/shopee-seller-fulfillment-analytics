{{ config(materialized='ephemeral') }}
-- Mỗi đơn trễ (gồm overdue backlog) vào đúng 1 nhóm nguyên nhân, theo thứ tự ưu tiên a → e (nhóm đầu tiên thỏa).
-- Seller chậm = is_slow_processing trong ana_seller_scorecard (median xử lý ≥ slow_seller_p50_h).
select
  l.*,
  case
    when l.carrier = 'Carrier_B_SIM' and l.delivery_city in ('Binh Duong', 'Can Tho')
         and l.ordered_date >= '2026-04-01'                                          then 'a'
    when coalesce(l.is_intra_city, false) and not coalesce(l.still_late_if_sla_4d, false) then 'b'
    when coalesce(s.is_slow_processing, false) and l.processing_hours > l.processing_p90_all_h then 'c'
    when coalesce(l.is_campaign, false)                                              then 'd'
    else 'e'
  end as root_cause_code
from {{ ref('int_late_incl_backlog') }} l
left join {{ ref('ana_seller_scorecard') }} s using (seller_id)
