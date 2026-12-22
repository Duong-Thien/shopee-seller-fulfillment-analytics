-- H4: trễ ngày campaign vs ngày thường trong CÙNG tháng × carrier × loại tuyến (đơn đã giao).
-- Loại phần gãy của Carrier B (BD/CT từ 01/04) để không lẫn nguyên nhân.
-- Median = percentile_cont (chính xác, tất định), tính theo cửa sổ cùng nhóm rồi lấy any_value.
with f as (
  select
    *,
    percentile_cont(processing_hours, 0.5) over (partition by ordered_month, carrier, route_type, is_campaign) as _proc_p50,
    percentile_cont(transit_hours, 0.5)    over (partition by ordered_month, carrier, route_type, is_campaign) as _transit_p50
  from {{ ref('fct_orders') }}
  where is_delivered
    and not (carrier = 'Carrier_B_SIM' and delivery_city in ('Binh Duong', 'Can Tho') and ordered_date >= '2026-04-01')
)
select
  ordered_month,
  carrier,
  route_type,
  is_campaign,
  count(*)                                                   as n_delivered,
  countif(is_late)                                           as n_late,
  avg(if(is_late, 1, 0))                                     as late_rate,
  any_value(_proc_p50)                                       as processing_p50_h,
  any_value(_transit_p50)                                    as transit_p50_h
from f
group by 1, 2, 3, 4
