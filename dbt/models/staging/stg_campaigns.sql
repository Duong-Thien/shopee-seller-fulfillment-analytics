select
    cast(campaign_id as string)          as campaign_id,
    campaign_name,
    cast(start_date as date)             as start_date,
    cast(end_date as date)               as end_date,
    cast(item_discount_rate as numeric)  as item_discount_rate,
    -- đổi tên: đây là TRẦN trợ giá/đơn, khác orders.shipping_subsidy_vnd (số trợ giá thực tế)
    cast(shipping_subsidy_vnd as int64)  as shipping_subsidy_cap_vnd
from {{ source('raw', 'campaigns') }}
