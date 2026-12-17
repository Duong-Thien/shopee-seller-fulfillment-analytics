-- is_late_incl_backlog: true cho mọi overdue backlog, null cho in_transit chưa tới hạn, = is_late cho đơn đã giao.
select order_id from {{ ref('fct_orders') }}
where (is_overdue_backlog and is_late_incl_backlog is not true)
   or (shipment_status = 'in_transit' and not is_overdue_backlog and is_late_incl_backlog is not null)
   or (delivered_at is not null and is_late_incl_backlog != is_late)
