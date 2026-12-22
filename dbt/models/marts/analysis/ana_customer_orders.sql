-- Checklist 9.5: phân bố số đơn/khách (mọi trạng thái) và số đơn delivered/khách. 1 dòng/nhóm số đơn.
with c as (
    select
        customer_id,
        count(*)              as n_orders,
        countif(is_delivered) as n_delivered
    from {{ ref('fct_orders') }}
    group by 1
)

select
    least(n_orders, 6)                                     as orders_bucket_sort,
    if(n_orders >= 6, '6+', cast(n_orders as string))      as orders_per_customer,
    count(*)                                               as n_customers,
    safe_divide(count(*), sum(count(*)) over ())           as share_customers,
    sum(n_orders)                                          as n_orders,
    safe_divide(sum(n_orders), sum(sum(n_orders)) over ()) as share_orders,
    countif(n_delivered >= 2)                              as n_customers_2plus_delivered
from c
group by 1, 2
