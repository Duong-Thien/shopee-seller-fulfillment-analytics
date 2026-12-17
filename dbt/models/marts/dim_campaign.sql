select
    campaign_id,
    campaign_name,
    start_date,
    end_date,
    date_diff(end_date, start_date, day) + 1 as n_days,
    item_discount_rate,
    shipping_subsidy_cap_vnd
from {{ ref('stg_campaigns') }}
