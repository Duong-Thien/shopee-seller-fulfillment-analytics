-- main_category = category có nhiều ĐƠN nhất của seller (theo category chính của từng đơn); hòa thì lấy theo alphabet.
with seller_cat as (
    select
        o.seller_id,
        i.main_category,
        count(*)                                                                             as n_orders,
        row_number() over (partition by o.seller_id order by count(*) desc, i.main_category) as rn
    from {{ ref('stg_orders') }} as o
    inner join {{ ref('int_order_items') }} as i using (order_id)
    group by 1, 2
),

seller_products as (
    select
        seller_id,
        count(*) as n_products
    from {{ ref('stg_products') }}
    group by 1
)

select
    s.seller_id,
    s.seller_label,
    s.origin_city,
    s.seller_tier,
    s.onboarded_date,
    s.fulfillment_model,
    sc.main_category,
    coalesce(sp.n_products, 0) as n_products
from {{ ref('stg_sellers') }} as s
left join seller_cat as sc on sc.seller_id = s.seller_id and sc.rn = 1
left join seller_products as sp on sp.seller_id = s.seller_id
