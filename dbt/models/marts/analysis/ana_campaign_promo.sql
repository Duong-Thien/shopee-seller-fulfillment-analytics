-- Checklist 9.2, 9.3: chiết khấu và trợ giá ship theo từng campaign; ngày thường gộp thành 1 dòng để so sánh.
-- Chiết khấu = item_discount / gross; trợ giá = shipping_subsidy (platform trả thay khách). Không phải lợi nhuận.
select
    coalesce(c.campaign_name, 'Normal days')                            as campaign,
    coalesce(c.start_date, date '2099-12-31')                           as sort_date,
    cast(any_value(c.item_discount_rate) as float64)                    as list_discount_rate,
    any_value(c.shipping_subsidy_cap_vnd)                               as subsidy_cap_vnd,
    count(distinct f.ordered_date)                                      as n_days,
    count(*)                                                            as n_orders,
    count(*) / count(distinct f.ordered_date)                           as orders_per_day,
    sum(f.gross_merchandise_vnd)                                        as gmv_vnd,
    sum(f.item_discount_vnd)                                            as item_discount_vnd,
    safe_divide(sum(f.item_discount_vnd), sum(f.gross_merchandise_vnd)) as discount_rate,
    sum(f.shipping_fee_vnd)                                             as shipping_fee_vnd,
    sum(f.shipping_subsidy_vnd)                                         as shipping_subsidy_vnd,
    safe_divide(sum(f.shipping_subsidy_vnd), count(*))                  as subsidy_per_order_vnd,
    safe_divide(sum(f.shipping_subsidy_vnd), sum(f.shipping_fee_vnd))   as subsidy_share_of_fee,
    sum(f.shipping_funding_gap_vnd)                                     as shipping_funding_gap_vnd,
    safe_divide(countif(f.is_cancelled), count(*))                      as cancellation_rate
from {{ ref('fct_orders') }} as f
left join {{ ref('dim_campaign') }} as c using (campaign_id)
group by 1, 2
