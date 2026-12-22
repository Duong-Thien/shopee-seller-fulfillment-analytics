-- H2: late rate nội tỉnh vs liên tỉnh với SLA hiện tại và các SLA giả định (lead time = delivered − ordered).
-- Loại phần gãy của Carrier B (BD/CT từ 01/04) để không lẫn hai nguyên nhân.
with f as (
  select * from {{ ref('fct_orders') }}
  where is_delivered
    and not (carrier = 'Carrier_B_SIM' and delivery_city in ('Binh Duong', 'Can Tho') and ordered_date >= '2026-04-01')
),
q as (
  select
    *,
    percentile_cont(transit_hours, 0.5)    over (partition by route_type) as _transit_p50,
    percentile_cont(transit_hours, 0.9)    over (partition by route_type) as _transit_p90,
    percentile_cont(processing_hours, 0.5) over (partition by route_type) as _proc_p50,
    percentile_cont(lead_time_hours, 0.5)  over (partition by route_type) as _lead_p50,
    percentile_cont(lead_time_hours, 0.9)  over (partition by route_type) as _lead_p90
  from f
)
select
  route_type,
  count(*)                                                   as n_delivered,
  any_value(sla_days)                                        as current_sla_days,
  avg(if(is_late, 1, 0))                                     as late_rate_current,
  any_value(_transit_p50)                                    as transit_p50_h,
  any_value(_transit_p90)                                    as transit_p90_h,
  any_value(_proc_p50)                                       as processing_p50_h,
  any_value(_lead_p50)                                       as lead_time_p50_h,
  any_value(_lead_p90)                                       as lead_time_p90_h,
  avg(if(lead_time_hours > 72, 1, 0))                        as late_rate_if_sla_3d,
  avg(if(lead_time_hours > 96, 1, 0))                        as late_rate_if_sla_4d,
  avg(if(lead_time_hours > 120, 1, 0))                       as late_rate_if_sla_5d
from q
group by 1
