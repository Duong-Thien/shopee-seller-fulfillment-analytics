-- Checklist 10.5, 10.6: rating đơn trễ vs đúng hạn TRONG từng nhóm (category, nhóm seller, loại tuyến) để kiểm confounding.
-- Mẫu số = đơn delivered có review. Liên hệ quan sát, không phải nhân quả.
with f as (
    select
        f.*,
        if(sc.is_slow_processing, 'Slow sellers (18)', 'Other sellers (132)') as seller_group
    from {{ ref('fct_orders') }} as f
    inner join {{ ref('ana_seller_scorecard') }} as sc using (seller_id)
    where f.is_delivered and f.has_review
),

u as (
    select
        1             as dim_order,
        'Category'    as dimension,
        main_category as segment,
        *
    from f
    union all
    select
        2,
        'Seller group',
        seller_group,
        *
    from f
    union all
    select
        3,
        'Route type',
        route_type,
        *
    from f
)

select
    row_number() over (order by dim_order, segment)                     as sort_key,
    dim_order,
    dimension,
    segment,
    concat(dimension, ': ', segment)                                    as segment_label,
    count(*)                                                            as n_reviews,
    countif(is_late)                                                    as n_reviews_late,
    avg(if(not is_late, rating, null))                                  as avg_rating_on_time,
    avg(if(is_late, rating, null))                                      as avg_rating_late,
    avg(if(not is_late, rating, null)) - avg(if(is_late, rating, null)) as rating_gap
from u
group by dim_order, dimension, segment, segment_label
