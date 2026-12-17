-- is_late chỉ có giá trị khi có delivered_at; không đơn in_transit/processing nào lọt vào mẫu số on-time.
select order_id from {{ ref('fct_orders') }}
where (is_late is not null) != (delivered_at is not null)
   or (is_late is not null and order_status != 'delivered')
