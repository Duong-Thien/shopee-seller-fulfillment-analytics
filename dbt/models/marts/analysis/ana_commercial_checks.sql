-- Checklist 9.5, 9.6, 11.2: kiểm tra dữ liệu cho trang Commercial. 1 dòng/kiểm tra.
with f as (select * from {{ ref('fct_orders') }}),

it as (
    select
        order_id,
        sum(gross_item_vnd)    as gross_items,
        sum(discount_item_vnd) as disc_items
    from {{ ref('fct_order_items') }}
    group by 1
),

recon as (
    select
        sum(f.gross_merchandise_vnd)                                                                                      as gross_orders,
        sum(it.gross_items)                                                                                               as gross_items,
        countif(f.gross_merchandise_vnd != it.gross_items or f.item_discount_vnd != it.disc_items or it.order_id is null) as n_mismatch
    from f left join it using (order_id)
),

basket as (
    select
        count(*)            as n_groups,
        coalesce(sum(n), 0) as n_orders
    from (select
        customer_id,
        datetime_trunc(ordered_at, minute) as m,
        count(*)                           as n
    from f
    group by 1, 2
    having count(*) > 1)
)

select
    1                                                                               as sort_order,
    'Item total vs order total'                                                     as check_name,
    format("Σ items %'d = Σ orders %'d VND", recon.gross_items, recon.gross_orders) as result,
    recon.n_mismatch                                                                as n_exceptions,
    'Orders whose gross or discount differs from the sum of their items'            as note
from recon
union all
select
    2,
    'Same customer, same minute',
    format('%d group(s), %d orders of %d', basket.n_groups, basket.n_orders, (select count(*) from f)),
    basket.n_groups,
    'Basket rule: orders of one customer in the same minute = one checkout split by seller. Too few to change repeat or AOV.'
from basket
union all
select
    3,
    'Orders with more than one category',
    format('%d of %d (%.0f%%)', countif(n_categories > 1), count(*), 100 * countif(n_categories > 1) / count(*)),
    countif(n_categories > 1),
    'Category GMV uses item lines; orders, late and rating use the main category of the order'
from f
union all
select
    4,
    'Platform revenue',
    'Not computed',
    0,
    'No commission or fee data: GMV and cash are not platform revenue'
