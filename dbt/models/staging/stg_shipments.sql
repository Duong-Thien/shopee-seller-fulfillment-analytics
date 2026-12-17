-- delivered_at null = vận đơn còn in_transit tại snapshot.
select
    cast(shipment_id as string)      as shipment_id,
    cast(order_id as string)         as order_id,
    carrier,
    cast(confirmed_at as datetime)   as confirmed_at,
    cast(handed_over_at as datetime) as handed_over_at,
    cast(promised_at as datetime)    as promised_at,
    cast(delivered_at as datetime)   as delivered_at,
    shipment_status,
    cast(shipping_cost_vnd as int64) as shipping_cost_vnd
from {{ source('raw', 'shipments') }}
