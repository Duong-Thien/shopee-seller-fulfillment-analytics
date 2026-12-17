-- H4: trễ ngày campaign vs ngày thường trong CÙNG tháng × carrier × loại tuyến (đơn đã giao).
-- Loại phần gãy của Carrier B (BD/CT từ 01/04) để không lẫn nguyên nhân.
select
  ordered_month,
  carrier,
  route_type,
  is_campaign,
  count(*)                                                   as n_delivered,
  countif(is_late)                                           as n_late,
  avg(if(is_late, 1, 0))                                     as late_rate,
  approx_quantiles(processing_hours, 100)[offset(50)]        as processing_p50_h,
  approx_quantiles(transit_hours, 100)[offset(50)]           as transit_p50_h
from `jda-k1.Dan_Shopee_mart.fct_orders`
where is_delivered
  and not (carrier = 'Carrier_B_SIM' and delivery_city in ('Binh Duong', 'Can Tho') and ordered_date >= '2026-04-01')
group by 1, 2, 3, 4
