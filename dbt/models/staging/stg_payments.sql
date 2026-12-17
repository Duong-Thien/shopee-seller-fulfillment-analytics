-- refund_reason null = không phải refund. amount_vnd luôn dương; đổi dấu ở intermediate/mart.
select
    cast(payment_id as string)       as payment_id,
    cast(order_id as string)         as order_id,
    cast(payment_at as datetime)     as payment_at,
    payment_type,
    payment_status,
    payment_method,
    cast(amount_vnd as int64)        as amount_vnd,
    currency,
    refund_reason
from {{ source('raw', 'payments') }}
