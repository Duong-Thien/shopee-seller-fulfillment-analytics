-- Không lọc dòng, không fill null. campaign_id null = đơn ngoài campaign; cancelled_at null = đơn không hủy.
select
    cast(order_id as string)                 as order_id,
    cast(customer_id as string)              as customer_id,
    cast(seller_id as string)                as seller_id,
    cast(campaign_id as string)              as campaign_id,
    cast(ordered_at as datetime)             as ordered_at,
    order_status,
    delivery_city,
    cast(gross_merchandise_vnd as int64)     as gross_merchandise_vnd,
    cast(item_discount_vnd as int64)         as item_discount_vnd,
    cast(shipping_fee_vnd as int64)          as shipping_fee_vnd,
    cast(shipping_subsidy_vnd as int64)      as shipping_subsidy_vnd,
    cast(customer_due_vnd as int64)          as customer_due_vnd,
    cast(cancelled_at as datetime)           as cancelled_at
from {{ source('raw', 'orders') }}
