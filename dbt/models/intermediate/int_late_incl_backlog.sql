-- Mọi đơn trễ theo cohort đặt: đã giao trễ + overdue backlog (in_transit quá hạn tại snapshot).
-- Dùng cho ana_late_root_cause (phân loại trong int_late_classified).
select
    order_id,
    seller_id,
    carrier,
    route,
    delivery_city,
    route_type,
    is_intra_city,
    is_campaign,
    ordered_at,
    ordered_date,
    ordered_month,
    delivered_at,
    is_overdue_backlog,
    processing_hours,
    lead_time_hours,
    -- nếu SLA nội tỉnh = 4 ngày thì đơn có còn trễ không:
    --   đã giao: lead time > 96h; backlog: hạn mới (ordered + 96h) vẫn trước snapshot
    case
        when delivered_at is not null then lead_time_hours > 96
        else datetime_add(ordered_at, interval 96 hour) < datetime '{{ var("snapshot_at") }}'
    end                                                            as still_late_if_sla_4d,  -- noqa: LT01
    (
        select distinct percentile_cont(processing_hours, 0.9) over ()
        from {{ ref('fct_orders') }}
        where shipment_id is not null
    ) as processing_p90_all_h  -- noqa: LT01
from {{ ref('fct_orders') }}
where is_late_incl_backlog
