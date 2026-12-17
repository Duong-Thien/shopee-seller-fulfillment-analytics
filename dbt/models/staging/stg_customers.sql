select
    cast(customer_id as string)      as customer_id,
    customer_label,
    city                             as customer_city,
    cast(registered_date as date)    as registered_date,
    acquisition_channel,
    age_band
from {{ source('raw', 'customers') }}
