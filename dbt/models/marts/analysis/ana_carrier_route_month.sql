-- H1 / câu 5: so carrier trên cùng tuyến (origin → delivery) và cùng tháng đặt.
with f as (
    select
        *,
        percentile_cont(transit_hours, 0.5) over (partition by ordered_month, carrier, route) as _transit_p50
    from {{ ref('fct_orders') }}
    where shipment_id is not null
)

select
    ordered_month,
    carrier,
    route,
    origin_city,
    delivery_city,
    route_type,
    countif(is_late_incl_backlog is not null)                                             as n_resolved,
    countif(is_late_incl_backlog)                                                         as n_late,
    safe_divide(countif(is_late_incl_backlog), countif(is_late_incl_backlog is not null)) as late_rate,
    any_value(_transit_p50)                                                               as transit_p50_h
from f
group by 1, 2, 3, 4, 5, 6
