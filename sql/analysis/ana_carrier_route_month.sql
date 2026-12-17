-- H1 / câu 5: so carrier trên cùng tuyến (origin → delivery) và cùng tháng đặt.
select
  ordered_month,
  carrier,
  route,
  origin_city,
  delivery_city,
  route_type,
  countif(is_late_incl_backlog is not null)                  as n_resolved,
  countif(is_late_incl_backlog)                              as n_late,
  safe_divide(countif(is_late_incl_backlog), countif(is_late_incl_backlog is not null)) as late_rate,
  approx_quantiles(transit_hours, 100)[offset(50)]           as transit_p50_h
from `jda-k1.Dan_Shopee_mart.fct_orders`
where shipment_id is not null
group by 1, 2, 3, 4, 5, 6
