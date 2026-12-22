-- Checklist 9.1: cơ cấu theo category. GMV/số lượng theo dòng item (đơn nhiều category được chia đúng theo item);
-- đơn, trễ, hủy, rating theo main_category của đơn (mỗi đơn đếm 1 lần; 58% đơn có > 1 category).
with i as (
  select category, sum(gross_item_vnd) as item_gmv_vnd, sum(discount_item_vnd) as item_discount_vnd, sum(quantity) as units
  from {{ ref('fct_order_items') }}
  group by 1
),
o as (
  select
    main_category                                            as category,
    count(*)                                                 as n_orders,
    countif(is_cancelled)                                    as n_cancelled,
    countif(is_delivered)                                    as n_delivered,
    countif(is_delivered and is_late)                        as n_late,
    countif(has_review)                                      as n_reviews,
    avg(rating)                                              as avg_rating
  from {{ ref('fct_orders') }}
  group by 1
)
select
  o.category,
  o.n_orders,
  safe_divide(o.n_orders, sum(o.n_orders) over ())           as share_orders,
  i.item_gmv_vnd,
  safe_divide(i.item_gmv_vnd, sum(i.item_gmv_vnd) over ())   as share_item_gmv,
  i.units,
  safe_divide(i.item_discount_vnd, i.item_gmv_vnd)           as discount_rate,
  o.n_cancelled,
  safe_divide(o.n_cancelled, o.n_orders)                     as cancellation_rate,
  o.n_delivered,
  o.n_late,
  safe_divide(o.n_late, o.n_delivered)                       as late_rate,
  o.n_reviews,
  o.avg_rating
from o
join i using (category)
