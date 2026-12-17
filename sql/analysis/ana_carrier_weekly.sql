-- H1 / câu 5: late rate theo tuần ĐẶT × carrier. Mẫu số theo cohort đặt: đơn đã giao + overdue backlog (tính là trễ).
select
  date_trunc(ordered_date, isoweek)                          as order_week,
  carrier,
  countif(is_late_incl_backlog is not null)                  as n_resolved,
  countif(is_late_incl_backlog)                              as n_late,
  safe_divide(countif(is_late_incl_backlog), countif(is_late_incl_backlog is not null)) as late_rate,
  countif(is_campaign)                                       as n_campaign,
  approx_quantiles(transit_hours, 100)[offset(50)]           as transit_p50_h,
  approx_quantiles(transit_hours, 100)[offset(90)]           as transit_p90_h
from `jda-k1.Dan_Shopee_mart.fct_orders`
where shipment_id is not null
group by 1, 2
order by 1, 2
