-- Gom order_items (1:N) về 1 dòng/đơn. Category chính của đơn = category có gross lớn nhất trong đơn.
with items as (
    select i.*, p.category, p.weight_kg
    from {{ ref('stg_order_items') }} i
    join {{ ref('stg_products') }} p using (product_id)
),
cat_rank as (
    select order_id, category,
           row_number() over (partition by order_id order by sum(gross_item_vnd) desc, category) as rn
    from items
    group by order_id, category
)
select
    i.order_id,
    count(*)                                 as n_item_lines,
    sum(i.quantity)                          as total_quantity,
    count(distinct i.category)               as n_categories,
    any_value(c.category)                    as main_category,
    sum(i.quantity * i.weight_kg)            as total_weight_kg,
    sum(i.gross_item_vnd)                    as items_gross_vnd,
    sum(i.discount_item_vnd)                 as items_discount_vnd,
    sum(i.net_item_vnd)                      as items_net_vnd,
    sum(i.cost_item_vnd)                     as items_cost_vnd
from items i
join cat_rank c on c.order_id = i.order_id and c.rn = 1
group by i.order_id
