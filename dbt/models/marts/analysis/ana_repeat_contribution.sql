-- Câu 8: đóng góp của khách mua lại (≥ 2 đơn delivered trong kỳ) vào đơn và GMV delivered.
with c as (
    select
        customer_id,
        countif(is_delivered) as n_deliv
    from {{ ref('fct_orders') }}
    group by 1
)

select
    if(c.n_deliv >= 2, 'Repeat (2+ delivered)', if(c.n_deliv = 1, 'One-time', 'No delivered order')) as customer_group,
    count(distinct f.customer_id)                                                                    as n_customers,
    countif(f.is_delivered)                                                                          as delivered_orders,
    sum(if(f.is_delivered, f.gross_merchandise_vnd, 0))                                              as delivered_gmv_vnd
from {{ ref('fct_orders') }} as f
inner join c using (customer_id)
group by 1
