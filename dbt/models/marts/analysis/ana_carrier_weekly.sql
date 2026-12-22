-- H1 / câu 5: late rate theo tuần ĐẶT × carrier. Mẫu số theo cohort đặt: đơn đã giao + overdue backlog (tính là trễ).
with f as (
    select
        *,
        date_trunc(ordered_date, isoweek)                                                                  as order_week,
        percentile_cont(transit_hours, 0.5) over (partition by date_trunc(ordered_date, isoweek), carrier) as _transit_p50,
        percentile_cont(transit_hours, 0.9) over (partition by date_trunc(ordered_date, isoweek), carrier) as _transit_p90
    from {{ ref('fct_orders') }}
    where shipment_id is not null
)

select
    order_week,
    carrier,
    countif(is_late_incl_backlog is not null)                                             as n_resolved,
    countif(is_late_incl_backlog)                                                         as n_late,
    safe_divide(countif(is_late_incl_backlog), countif(is_late_incl_backlog is not null)) as late_rate,
    countif(is_campaign)                                                                  as n_campaign,
    any_value(_transit_p50)                                                               as transit_p50_h,
    any_value(_transit_p90)                                                               as transit_p90_h
from f
group by 1, 2
order by 1, 2
