select
    cast(seller_id as string)        as seller_id,
    seller_label,
    origin_city,
    seller_tier,
    cast(onboarded_date as date)     as onboarded_date,
    fulfillment_model
from {{ source('raw', 'sellers') }}
