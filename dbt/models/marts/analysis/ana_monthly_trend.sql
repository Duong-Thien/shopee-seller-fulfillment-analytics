-- Câu 1: đơn, delivered, GMV, AOV theo tháng ĐẶT; tách tăng trưởng do số đơn vs giá trị/đơn.
select
    ordered_month,
    count(*)                                                                          as orders_placed,
    countif(is_delivered)                                                             as delivered_orders,
    countif(is_cancelled)                                                             as cancelled_orders,
    countif(order_status in ('processing', 'shipped'))                                as open_orders,
    sum(gross_merchandise_vnd)                                                        as gmv_all_vnd,
    sum(if(is_delivered, gross_merchandise_vnd, 0))                                   as delivered_gmv_vnd,
    sum(if(is_delivered, net_merchandise_vnd, 0))                                     as net_merchandise_vnd,
    safe_divide(sum(if(is_delivered, net_merchandise_vnd, 0)), countif(is_delivered)) as delivered_aov_vnd,
    safe_divide(countif(is_cancelled), count(*))                                      as cancellation_rate,
    countif(is_campaign)                                                              as campaign_orders
from {{ ref('fct_orders') }}
group by 1
order by 1
