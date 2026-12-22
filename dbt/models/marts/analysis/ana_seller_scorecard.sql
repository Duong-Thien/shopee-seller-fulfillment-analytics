-- Câu 3, 4, 9: 1 dòng/seller. Xếp hạng theo số đơn trễ seller-avoidable, chỉ seller đủ mẫu (≥ min_seller_orders đơn delivered).
-- Trễ: đơn delivered (int_late_orders). Hủy: mọi đơn. Median/P90 = percentile_cont (nội suy tuyến tính).
with late as (
    select * from {{ ref('int_late_orders') }}
),

o as (
    select
        seller_id,
        count(*)              as n_orders,
        countif(is_cancelled) as n_cancelled
    from {{ ref('fct_orders') }}
    group by 1
),

d as (
    select
        seller_id,
        count(*)                                                                                                as n_delivered,
        countif(is_late)                                                                                        as n_late,
        countif(seller_avoidable)                                                                               as n_seller_avoidable,
        countif(carrier_avoidable)                                                                              as n_carrier_avoidable,
        avg(rating)                                                                                             as avg_rating,
        countif(has_review)                                                                                     as n_reviews,
        -- trước / sau: late rate đơn delivered theo tháng đặt Jan–Mar vs Apr–Jun
        safe_divide(countif(is_late and ordered_month < '2026-04-01'), countif(ordered_month < '2026-04-01'))   as late_rate_jan_mar,
        safe_divide(countif(is_late and ordered_month >= '2026-04-01'), countif(ordered_month >= '2026-04-01')) as late_rate_apr_jun
    from late
    group by 1
),

q as (
    select distinct
        seller_id,
        percentile_cont(processing_hours, 0.5) over (partition by seller_id) as processing_p50_h,
        percentile_cont(processing_hours, 0.9) over (partition by seller_id) as processing_p90_h,
        percentile_cont(transit_hours, 0.5) over (partition by seller_id)    as transit_p50_h
    from late
),

overall as (
    select avg(if(is_late, 1, 0)) as late_rate_overall from late
),

s as (
    select
        o.seller_id,
        o.n_orders,
        o.n_cancelled,
        d.n_delivered,
        d.n_late,
        d.n_seller_avoidable,
        d.n_carrier_avoidable,
        q.processing_p50_h,
        q.processing_p90_h,
        q.transit_p50_h,
        d.avg_rating,
        d.n_reviews,
        d.late_rate_jan_mar,
        d.late_rate_apr_jun,
        safe_divide(o.n_cancelled, o.n_orders)            as cancellation_rate,
        safe_divide(d.n_late, d.n_delivered)              as late_rate,
        {{ wilson('d.n_late', 'd.n_delivered', 'low') }}  as late_rate_ci_low,
        {{ wilson('d.n_late', 'd.n_delivered', 'high') }} as late_rate_ci_high,
        overall.late_rate_overall
    from o
    left join d using (seller_id)
    left join q using (seller_id)
    cross join overall
),

flags as (
    select
        *,
        coalesce(late_rate_ci_low > late_rate_overall, false)               as is_late_significantly_high,
        coalesce(processing_p50_h >= {{ var('slow_seller_p50_h') }}, false) as is_slow_processing,
        coalesce(n_delivered >= {{ var('min_seller_orders') }}, false)      as is_eligible
    from s
),

ranked as (
    select
        *,
        row_number() over (order by is_eligible desc, n_seller_avoidable desc, late_rate desc, seller_id asc) as rn
    from flags
)

select
    * except (rn, late_rate_jan_mar, late_rate_apr_jun),
    cast(if(is_eligible, rn, null) as float64)     as priority_rank,
    is_eligible and rn <= {{ var('top_sellers') }} as is_selected,
    late_rate_jan_mar,
    late_rate_apr_jun
from ranked
