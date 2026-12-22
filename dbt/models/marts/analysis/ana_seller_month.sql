-- Câu 3 / checklist 8.1, 8.4, 8.5: 1 dòng/seller × tháng đặt, kèm thuộc tính seller (tier, fulfillment model, nhóm xử lý).
-- Late rate = đơn delivered trễ / đơn delivered (cohort tháng đặt). Dùng cho bảng tier × fulfillment và xu hướng theo seller.
with f as (
    select
        *,
        percentile_cont(processing_hours, 0.5) over (partition by seller_id, ordered_month) as _proc_p50
    from {{ ref('fct_orders') }}
)

select
    f.seller_id,
    f.ordered_month,
    s.seller_tier,
    s.fulfillment_model,
    s.main_category,
    sc.is_slow_processing,
    count(*)                                                                    as n_orders,
    countif(f.is_cancelled)                                                     as n_cancelled,
    safe_divide(countif(f.is_cancelled), count(*))                              as cancellation_rate,
    countif(f.is_delivered)                                                     as n_delivered,
    countif(f.is_delivered and f.is_late)                                       as n_late,
    safe_divide(countif(f.is_delivered and f.is_late), countif(f.is_delivered)) as late_rate,
    sum(if(f.is_delivered, f.gross_merchandise_vnd, 0))                         as delivered_gmv_vnd,
    any_value(f._proc_p50)                                                      as processing_p50_h,
    countif(f.has_review)                                                       as n_reviews,
    avg(f.rating)                                                               as avg_rating
from f
inner join {{ ref('dim_seller') }} as s using (seller_id)
inner join {{ ref('ana_seller_scorecard') }} as sc using (seller_id)
group by 1, 2, 3, 4, 5, 6
