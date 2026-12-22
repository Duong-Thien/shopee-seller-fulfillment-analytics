-- Lịch 2026-01-01 → 2026-07-31 (phủ kỳ phân tích + snapshot + hạn giao sau snapshot).
with d as (
    select day as date_day
    from unnest(generate_date_array('2026-01-01', '2026-07-31')) as day
)

select
    d.date_day,
    extract(year from d.date_day)                                                as year,
    extract(quarter from d.date_day)                                             as quarter,
    extract(month from d.date_day)                                               as month_num,
    format_date('%Y-%m', d.date_day)                                             as year_month,
    format_date('%b %Y', d.date_day)                                             as month_label,
    date_trunc(d.date_day, month)                                                as month_start,
    date_trunc(d.date_day, isoweek)                                              as week_start,      -- thứ Hai
    extract(isoweek from d.date_day)                                             as iso_week,
    extract(dayofweek from d.date_day)                                           as day_of_week,     -- 1 = Chủ nhật
    format_date('%a', d.date_day)                                                as day_name,
    extract(dayofweek from d.date_day) in (1, 7)                                 as is_weekend,
    d.date_day between '{{ var("period_start") }}' and '{{ var("period_end") }}' as is_in_period,
    c.campaign_id,
    c.campaign_name,
    c.campaign_id is not null                                                    as is_campaign_day
from d
left join {{ ref('stg_campaigns') }} as c
    on d.date_day between c.start_date and c.end_date
