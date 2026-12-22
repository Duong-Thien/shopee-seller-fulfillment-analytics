-- Gom payments (1:N) về 1 dòng/đơn để join vào fct_orders không bị fan-out.
-- Chỉ payment_status = success tác động tiền. Đơn không có dòng nào ở đây = chưa thu (chủ yếu COD chưa giao).
select
    order_id,
    count(*)                                                                              as n_payment_rows,
    countif(payment_type = 'charge')                                                      as n_charge_attempts,
    countif(payment_type = 'charge' and payment_status = 'failed')                        as n_charge_failed,
    countif(payment_type = 'charge' and payment_status = 'pending')                       as n_charge_pending,
    countif(payment_type = 'charge' and payment_status = 'success')                       as n_charge_success,
    sum(if(payment_type = 'charge' and payment_status = 'success', amount_vnd, 0))        as charge_success_vnd,
    sum(if(payment_type = 'refund' and payment_status = 'success', amount_vnd, 0))        as refund_success_vnd,
    sum(if(
        payment_type = 'refund' and payment_status = 'success'
        and refund_reason = 'order_cancelled', amount_vnd, 0
    ))                                                                                    as refund_cancelled_vnd,
    sum(if(
        payment_type = 'refund' and payment_status = 'success'
        and refund_reason = 'partial_return', amount_vnd, 0
    ))                                                                                    as refund_partial_return_vnd,
    sum(case
        when payment_status != 'success' then 0
        when payment_type = 'charge' then amount_vnd
        when payment_type = 'refund' then -amount_vnd
    end)                                                                                  as net_captured_vnd,
    -- phương thức của lần charge success (mỗi đơn tối đa 1 lần success — đã QA)
    max(if(payment_type = 'charge' and payment_status = 'success', payment_method, null)) as payment_method,
    min(if(payment_type = 'charge' and payment_status = 'success', payment_at, null))     as charge_success_at
from {{ ref('stg_payments') }}
group by order_id
