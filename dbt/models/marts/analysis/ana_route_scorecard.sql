-- Câu 4, 5, 9: 1 dòng/tuyến origin → delivery (đơn delivered). Xếp hạng theo số đơn trễ carrier-avoidable,
-- chỉ tuyến đủ mẫu (≥ min_route_delivered). top_avoidable_carrier = carrier đóng góp nhiều đơn carrier-avoidable nhất.
with late as (
    select * from {{ ref('int_late_orders') }}
),

g as (
    select
        route,
        origin_city,
        delivery_city,
        route_type,
        count(*)                   as n_delivered,
        countif(is_late)           as n_late,
        countif(carrier_avoidable) as n_carrier_avoidable,
        countif(seller_avoidable)  as n_seller_avoidable,
        countif(sla_only)          as n_sla_only
    from late
    group by 1, 2, 3, 4
),

q as (
    select distinct
        route,
        percentile_cont(transit_hours, 0.5) over (partition by route) as transit_p50_h,
        percentile_cont(transit_hours, 0.9) over (partition by route) as transit_p90_h
    from late
),

top_c as (
    select
        route,
        carrier            as top_avoidable_carrier,
        cast(n as float64) as n_top_carrier_avoidable
    from (select
        route,
        carrier,
        count(*) as n
    from late
    where carrier_avoidable
    group by 1, 2)
    qualify row_number() over (partition by route order by n desc, carrier asc) = 1
),

r as (
    select
        g.*,
        q.transit_p50_h,
        q.transit_p90_h,
        top_c.top_avoidable_carrier,
        top_c.n_top_carrier_avoidable,
        safe_divide(g.n_late, g.n_delivered)              as late_rate,
        {{ wilson('g.n_late', 'g.n_delivered', 'low') }}  as late_rate_ci_low,
        {{ wilson('g.n_late', 'g.n_delivered', 'high') }} as late_rate_ci_high,
        g.n_delivered >= {{ var('min_route_delivered') }} as is_eligible
    from g
    left join q using (route)
    left join top_c using (route)
),

ranked as (
    select
        *,
        row_number() over (order by is_eligible desc, n_carrier_avoidable desc, late_rate desc, route asc) as priority_rank
    from r
)

select
    *,
    is_eligible and priority_rank <= {{ var('top_routes') }} as is_selected
from ranked
