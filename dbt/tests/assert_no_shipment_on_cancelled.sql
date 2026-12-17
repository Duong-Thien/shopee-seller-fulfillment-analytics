-- Đơn cancelled không được có vận đơn (đã kiểm 18/12/2026: 0).
-- Nếu test này fail: có đơn hủy sau bàn giao → phải tách chi phí ship của chúng thành cột riêng trong shipping funding gap.
select order_id from {{ ref('fct_orders') }}
where is_cancelled and shipment_id is not null
