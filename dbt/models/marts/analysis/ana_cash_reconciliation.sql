-- Câu 7: đối soát tiền theo trạng thái đơn: GMV → net merchandise → customer due → charge success → refund → net captured.
select
    order_status,
    count(*)                                                                              as n_orders,
    sum(gross_merchandise_vnd)                                                            as gross_merchandise_vnd,
    sum(item_discount_vnd)                                                                as item_discount_vnd,
    sum(net_merchandise_vnd)                                                              as net_merchandise_vnd,
    sum(shipping_fee_vnd)                                                                 as shipping_fee_vnd,
    sum(shipping_subsidy_vnd)                                                             as shipping_subsidy_vnd,
    sum(customer_due_vnd)                                                                 as customer_due_vnd,
    sum(charge_success_vnd)                                                               as charge_success_vnd,
    sum(refund_cancelled_vnd)                                                             as refund_cancelled_vnd,
    sum(refund_partial_return_vnd)                                                        as refund_partial_return_vnd,
    sum(net_captured_vnd)                                                                 as net_captured_vnd,
    -- tiền khách còn phải trả nhưng chưa thu (COD chưa giao). Đơn cancelled không còn nợ → null.
    if(order_status = 'cancelled', null, sum(customer_due_vnd) - sum(charge_success_vnd)) as not_collected_vnd,
    countif(payment_method is null)                                                       as n_orders_not_charged,
    sum(n_charge_failed)                                                                  as n_charge_failed
from {{ ref('fct_orders') }}
group by 1
