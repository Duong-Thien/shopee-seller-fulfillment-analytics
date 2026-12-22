-- Đơn đã giao + cờ "trễ có thể tránh" theo 3 phản thực (counterfactual), dùng cho câu 4 & câu 9.
--   seller_avoidable : nếu seller xử lý bằng median toàn sàn thì đơn kịp hạn
--   carrier_avoidable: nếu transit không vượt P90 của vận hành bình thường (Q1, ngày thường, cùng loại tuyến) thì kịp hạn
--   sla_only         : đơn nội tỉnh trễ nhưng lead time ≤ 5 ngày (sẽ đúng hạn với SLA liên tỉnh)
with f as (
    select * from {{ ref('fct_orders') }}
    where is_delivered
),

-- Phân vị = percentile_cont (chính xác, tất định).
normal as (
    select * from f
    where ordered_date < '2026-04-01' and not is_campaign
),

bench as (
    select
        (select distinct percentile_cont(processing_hours, 0.5) over () from f) as proc_p50_h,
        (
            select distinct percentile_cont(transit_hours, 0.9) over () from normal
            where route_type = 'Intra-city'
        )                                                                       as transit_p90_intra_h,
        (
            select distinct percentile_cont(transit_hours, 0.9) over () from normal
            where route_type = 'Inter-city'
        )                                                                       as transit_p90_inter_h
)

select
    f.order_id,
    f.seller_id,
    f.carrier,
    f.route,
    f.origin_city,
    f.delivery_city,
    f.route_type,
    f.ordered_month,
    f.is_campaign,
    f.is_late,
    f.processing_hours,
    f.transit_hours,
    f.delay_vs_promise_hours,
    f.lead_time_hours,
    f.rating,
    f.has_review,
    b.proc_p50_h,
    if(f.route_type = 'Intra-city', b.transit_p90_intra_h, b.transit_p90_inter_h)            as transit_bench_h,
    f.is_late and f.delay_vs_promise_hours <= greatest(f.processing_hours - b.proc_p50_h, 0) as seller_avoidable,
    f.is_late and f.delay_vs_promise_hours <= greatest(
        f.transit_hours
        - if(f.route_type = 'Intra-city', b.transit_p90_intra_h, b.transit_p90_inter_h), 0
    )                                                                                        as carrier_avoidable,
    f.is_late and f.route_type = 'Intra-city' and f.lead_time_hours <= 120                   as sla_only
from f cross join bench as b
