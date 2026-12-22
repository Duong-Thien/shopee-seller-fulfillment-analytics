-- 5 tình huống lọc trang Fulfillment (slicer Tháng đặt × Carrier), kết quả kỳ vọng tính trên mart. So với DAX: pbi/dax/slicer_scenarios.dax.
-- Tháng = tháng đặt (dim_date active với ordered_date / order_week / ordered_month). Weekly: tuần có ngày bắt đầu trong tháng.
with sc as (
  select 'S1 no selection' as scenario, [1,2,3,4,5,6] as months, ['Carrier_A_SIM','Carrier_B_SIM','SPX_SIM'] as carriers union all
  select 'S2 Apr', [4], ['Carrier_A_SIM','Carrier_B_SIM','SPX_SIM'] union all
  select 'S3 Carrier_B', [1,2,3,4,5,6], ['Carrier_B_SIM'] union all
  select 'S4 Mar x Carrier_B', [3], ['Carrier_B_SIM'] union all
  select 'S5 Apr-Jun x Carrier_A + SPX', [4,5,6], ['Carrier_A_SIM','SPX_SIM']
),
f as (select * from {{ ref('fct_orders') }}),
fx as (
  select sc.scenario,
    safe_divide(countif(f.is_late_incl_backlog), countif(f.is_delivered) + countif(f.is_overdue_backlog)) as late_rate_cohort,
    countif(f.is_overdue_backlog) as overdue_backlog
  from sc join f on extract(month from f.ordered_date) in unnest(sc.months) and f.carrier in unnest(sc.carriers)
  group by 1
),
p90 as (
  select distinct sc.scenario, percentile_cont(f.transit_hours, 0.9) over (partition by sc.scenario) as transit_p90_h
  from sc join f on extract(month from f.ordered_date) in unnest(sc.months) and f.carrier in unnest(sc.carriers)
  where f.transit_hours is not null
),
wk as (
  select sc.scenario, safe_divide(sum(w.n_late), sum(w.n_resolved)) as weekly_late_rate
  from sc join {{ ref('ana_carrier_weekly') }} w
    on extract(year from w.order_week) = 2026 and extract(month from w.order_week) in unnest(sc.months) and w.carrier in unnest(sc.carriers)
  group by 1
),
rt as (
  select sc.scenario, safe_divide(sum(r.n_late), sum(r.n_resolved)) as route_late_rate
  from sc join {{ ref('ana_carrier_route_month') }} r
    on extract(month from r.ordered_month) in unnest(sc.months) and r.carrier in unnest(sc.carriers)
  group by 1
)
select * from fx join p90 using (scenario) join wk using (scenario) join rt using (scenario)
order by scenario
