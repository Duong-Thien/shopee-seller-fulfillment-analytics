select
    carrier,
    replace(carrier, '_SIM', '')        as carrier_name,
    carrier = 'SPX_SIM'                 as is_platform_carrier
from (select distinct carrier from {{ ref('stg_shipments') }})
