-- 1 dòng/payment. signed_amount_vnd: charge success +, refund success −, failed/pending 0.
select
    p.payment_id,
    p.order_id,
    o.customer_id,
    o.seller_id,
    o.order_status,
    p.payment_at,
    date(p.payment_at)                                  as payment_date,
    p.payment_type,
    p.payment_status,
    p.payment_method,
    p.amount_vnd,
    p.currency,
    p.refund_reason,
    p.payment_status = 'success'                        as is_success,
    case when p.payment_status != 'success' then 0
         when p.payment_type = 'charge' then p.amount_vnd
         else -p.amount_vnd end                         as signed_amount_vnd
from {{ ref('stg_payments') }} p
join {{ ref('stg_orders') }} o using (order_id)
