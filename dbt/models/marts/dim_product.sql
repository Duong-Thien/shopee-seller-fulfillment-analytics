-- seller_id giữ làm thuộc tính, KHÔNG tạo quan hệ seller→product trong Power BI (tránh 2 đường lọc seller→items).
select
    p.product_id,
    p.product_label,
    p.category,
    p.seller_id,
    s.seller_label,
    p.list_price_vnd,
    p.unit_cost_vnd,
    p.weight_kg
from {{ ref('stg_products') }} as p
left join {{ ref('stg_sellers') }} as s using (seller_id)
