-- Câu 2: ngày campaign vs ngày thường trong CÙNG tháng đặt (mọi đơn): đơn/ngày, hủy, GMV, giảm giá, trợ giá ship, cơ cấu ngành.
select
  ordered_month,
  is_campaign,
  count(distinct ordered_date)                               as n_days,
  count(*)                                                   as n_orders,
  count(*) / count(distinct ordered_date)                    as orders_per_day,
  countif(is_cancelled)                                      as n_cancelled,
  safe_divide(countif(is_cancelled), count(*))               as cancellation_rate,
  sum(gross_merchandise_vnd)                                 as gmv_vnd,
  sum(item_discount_vnd)                                     as item_discount_vnd,
  sum(shipping_subsidy_vnd)                                  as shipping_subsidy_vnd,
  sum(shipping_funding_gap_vnd)                              as shipping_funding_gap_vnd,
  countif(main_category = 'Electronics') / count(*)          as share_electronics,
  countif(main_category = 'Fashion') / count(*)              as share_fashion,
  countif(main_category = 'Beauty') / count(*)               as share_beauty,
  countif(main_category = 'Home') / count(*)                 as share_home,
  countif(main_category = 'Sports') / count(*)               as share_sports
from `jda-k1.Dan_Shopee_mart.fct_orders`
group by 1, 2
