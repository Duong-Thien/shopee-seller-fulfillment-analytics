select
    cast(product_id as string)       as product_id,
    cast(seller_id as string)        as seller_id,
    product_label,
    category,
    cast(list_price_vnd as int64)    as list_price_vnd,
    cast(unit_cost_vnd as int64)     as unit_cost_vnd,
    cast(weight_kg as numeric)       as weight_kg
from {{ source('raw', 'products') }}
