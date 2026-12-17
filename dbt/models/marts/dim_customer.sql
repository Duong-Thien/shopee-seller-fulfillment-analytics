select
    customer_id,
    customer_label,
    customer_city,
    registered_date,
    acquisition_channel,
    age_band
from {{ ref('stg_customers') }}
