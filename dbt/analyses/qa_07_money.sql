-- QA 07: tính nhất quán tiền giữa orders và order_items
with it as (
  select order_id, sum(gross_item_vnd) gross, sum(discount_item_vnd) disc, sum(net_item_vnd) net,
         countif(gross_item_vnd != quantity * unit_price_vnd) bad_gross_line,
         countif(net_item_vnd != gross_item_vnd - discount_item_vnd) bad_net_line,
         countif(quantity <= 0) bad_qty, count(*) n_items
  from {{ source('raw','order_items') }} group by 1
),
o as (select * from {{ source('raw','orders') }})
select 'orders không có item' rule_name, countif(it.order_id is null) n_violations, count(*) n_scope from o left join it using(order_id)
union all select 'gross đơn ≠ Σ gross_item', countif(o.gross_merchandise_vnd != it.gross), count(*) from o join it using(order_id)
union all select 'discount đơn ≠ Σ discount_item', countif(o.item_discount_vnd != it.disc), count(*) from o join it using(order_id)
union all select 'dòng item: gross ≠ qty × price', sum(bad_gross_line), sum(n_items) from it
union all select 'dòng item: net ≠ gross − discount', sum(bad_net_line), sum(n_items) from it
union all select 'dòng item: quantity ≤ 0', sum(bad_qty), sum(n_items) from it
union all select 'customer_due ≠ gross − disc + fee − subsidy', countif(customer_due_vnd != gross_merchandise_vnd - item_discount_vnd + shipping_fee_vnd - shipping_subsidy_vnd), count(*) from o
union all select 'subsidy > shipping_fee', countif(shipping_subsidy_vnd > shipping_fee_vnd), count(*) from o
union all select 'subsidy > 0 nhưng không có campaign', countif(shipping_subsidy_vnd > 0 and campaign_id is null), countif(shipping_subsidy_vnd > 0) from o
union all select 'discount > 0 nhưng không có campaign', countif(item_discount_vnd > 0 and campaign_id is null), countif(item_discount_vnd > 0) from o
union all select 'campaign_id nhưng ordered_at ngoài ngày campaign', countif(date(o.ordered_at) not between c.start_date and c.end_date), count(*) from o join {{ source('raw','campaigns') }} c using(campaign_id)
union all select 'ngày campaign nhưng campaign_id null', countif(o.campaign_id is null), count(*) from o join {{ source('raw','campaigns') }} c on date(o.ordered_at) between c.start_date and c.end_date
union all select 'item.product thuộc seller khác seller của đơn', countif(p.seller_id != o.seller_id), count(*) from {{ source('raw','order_items') }} i join o using(order_id) join {{ source('raw','products') }} p using(product_id)
order by 1
