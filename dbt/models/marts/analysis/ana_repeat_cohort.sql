-- Câu 8: repeat 30 ngày theo tháng first delivered. Chỉ khách đủ 30 ngày quan sát vào mẫu số (censor cuối kỳ).
select
    date_trunc(date(first_delivered_at), month)                          as first_delivered_month,
    count(*)                                                             as n_customers,
    countif(is_repeat_eligible_30d)                                      as n_eligible,
    countif(is_repeat_30d)                                               as n_repeat,
    safe_divide(countif(is_repeat_30d), countif(is_repeat_eligible_30d)) as repeat_rate_30d
from {{ ref('fct_orders') }}
where is_first_delivered_order
group by 1
order by 1
