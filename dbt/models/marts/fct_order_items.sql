-- 1 dòng/order_item. seller_id lấy từ ĐƠN (một đường lọc seller duy nhất: dim_seller → fct_order_items).
select
    i.order_item_id,
    i.order_id,
    i.product_id,
    o.seller_id,
    o.customer_id,
    o.campaign_id,
    p.category,
    o.order_status,
    o.ordered_at,
    date(o.ordered_at)                         as ordered_date,
    o.campaign_id is not null                  as is_campaign,
    i.quantity,
    i.unit_price_vnd,
    i.gross_item_vnd,
    i.discount_item_vnd,
    i.net_item_vnd,
    i.cost_item_vnd,
    i.net_item_vnd - i.cost_item_vnd           as seller_margin_vnd,   -- margin phía seller (giả định), không phải lợi nhuận nền tảng
    i.quantity * p.weight_kg                   as line_weight_kg
from {{ ref('stg_order_items') }} i
join {{ ref('stg_orders') }} o using (order_id)
join {{ ref('stg_products') }} p using (product_id)
