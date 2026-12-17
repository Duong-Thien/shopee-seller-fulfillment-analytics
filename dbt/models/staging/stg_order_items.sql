select
    cast(order_item_id as string)    as order_item_id,
    cast(order_id as string)         as order_id,
    cast(product_id as string)       as product_id,
    cast(quantity as int64)          as quantity,
    cast(unit_price_vnd as int64)    as unit_price_vnd,
    cast(gross_item_vnd as int64)    as gross_item_vnd,
    cast(discount_item_vnd as int64) as discount_item_vnd,
    cast(net_item_vnd as int64)      as net_item_vnd,
    cast(cost_item_vnd as int64)     as cost_item_vnd
from {{ source('raw', 'order_items') }}
