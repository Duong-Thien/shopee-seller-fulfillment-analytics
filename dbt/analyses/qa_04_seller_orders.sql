-- QA 04: phân bố số đơn / seller (chọn ngưỡng mẫu tối thiểu)
with per_seller as (
  select seller_id, count(*) n_orders, countif(order_status='delivered') n_delivered
  from {{ source('raw','orders') }} group by 1
)
select 'orders' metric, count(*) n_sellers,
       min(n_orders) min_v, approx_quantiles(n_orders, 100)[offset(10)] p10, approx_quantiles(n_orders, 100)[offset(25)] p25,
       approx_quantiles(n_orders, 100)[offset(50)] p50, approx_quantiles(n_orders, 100)[offset(75)] p75,
       approx_quantiles(n_orders, 100)[offset(90)] p90, max(n_orders) max_v,
       countif(n_orders >= 100) ge_100, countif(n_orders >= 200) ge_200, countif(n_orders >= 300) ge_300,
       sum(if(n_orders >= 200, n_orders, 0)) / sum(n_orders) share_orders_ge_200
from per_seller
union all
select 'delivered', count(*), min(n_delivered), approx_quantiles(n_delivered, 100)[offset(10)], approx_quantiles(n_delivered, 100)[offset(25)],
       approx_quantiles(n_delivered, 100)[offset(50)], approx_quantiles(n_delivered, 100)[offset(75)],
       approx_quantiles(n_delivered, 100)[offset(90)], max(n_delivered),
       countif(n_delivered >= 100), countif(n_delivered >= 200), countif(n_delivered >= 300),
       sum(if(n_delivered >= 200, n_delivered, 0)) / sum(n_delivered)
from per_seller
