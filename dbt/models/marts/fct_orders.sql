-- fct_orders = order_360: 1 dòng/đơn. Mọi bảng 1:N đã gom về cấp đơn ở intermediate trước khi join.
{% set snap = "datetime '" ~ var('snapshot_at') ~ "'" %}

with o as (select * from {{ ref('stg_orders') }}),

s as (select * from {{ ref('stg_shipments') }}),

r as (select * from {{ ref('stg_reviews') }}),

se as (select * from {{ ref('stg_sellers') }}),

pay as (select * from {{ ref('int_order_payments') }}),

it as (select * from {{ ref('int_order_items') }}),

base as (
    select
        -- khóa
        o.order_id,
        o.customer_id,
        o.seller_id,
        o.campaign_id,
        s.shipment_id,
        s.carrier,

        -- trạng thái
        o.order_status,
        s.shipment_status,

        -- thời gian
        o.ordered_at,
        date(o.ordered_at)                                                               as ordered_date,
        date_trunc(date(o.ordered_at), month)                                            as ordered_month,
        s.confirmed_at,
        s.handed_over_at,
        s.promised_at,
        s.delivered_at,
        date(s.delivered_at)                                                             as delivered_date,
        o.cancelled_at,

        -- tuyến
        se.origin_city,
        o.delivery_city,
        concat(se.origin_city, ' → ', o.delivery_city)                                   as route,
        se.origin_city = o.delivery_city                                                 as is_intra_city,
        if(se.origin_city = o.delivery_city, 'Intra-city', 'Inter-city')                 as route_type,

        -- thời lượng (giờ); null khi mốc thời gian chưa xảy ra
        round(datetime_diff(s.promised_at, o.ordered_at, second) / 86400, 2)             as sla_days,
        datetime_diff(s.confirmed_at, o.ordered_at, second) / 3600                       as confirm_hours,
        datetime_diff(s.handed_over_at, s.confirmed_at, second) / 3600                   as processing_hours,
        datetime_diff(s.delivered_at, s.handed_over_at, second) / 3600                   as transit_hours,
        datetime_diff(s.delivered_at, o.ordered_at, second) / 3600                       as lead_time_hours,
        datetime_diff(s.delivered_at, s.promised_at, second) / 3600                      as delay_vs_promise_hours,

        -- tiền (VND)
        o.gross_merchandise_vnd,
        o.item_discount_vnd,
        o.gross_merchandise_vnd - o.item_discount_vnd                                    as net_merchandise_vnd,
        o.shipping_fee_vnd,
        o.shipping_subsidy_vnd,
        o.customer_due_vnd,
        s.shipping_cost_vnd,
        -- chênh lệch phí giao nhận: chỉ cho đơn đã bàn giao (có vận đơn)
        if(
            s.shipment_id is not null,
            s.shipping_cost_vnd - (o.shipping_fee_vnd - o.shipping_subsidy_vnd), null
        )    as shipping_funding_gap_vnd,  -- noqa: LT01

        coalesce(pay.n_payment_rows, 0)                                                  as n_payment_rows,
        coalesce(pay.n_charge_failed, 0)                                                 as n_charge_failed,
        coalesce(pay.n_charge_pending, 0)                                                as n_charge_pending,
        coalesce(pay.charge_success_vnd, 0)                                              as charge_success_vnd,
        coalesce(pay.refund_success_vnd, 0)                                              as refund_success_vnd,
        coalesce(pay.refund_cancelled_vnd, 0)                                            as refund_cancelled_vnd,
        coalesce(pay.refund_partial_return_vnd, 0)                                       as refund_partial_return_vnd,
        coalesce(pay.net_captured_vnd, 0)                                                as net_captured_vnd,
        pay.payment_method,                   -- null = chưa có charge success (COD chưa thu / chưa thanh toán)
        pay.charge_success_at,

        -- items
        it.n_item_lines,
        it.total_quantity,
        it.n_categories,
        it.main_category,
        it.total_weight_kg,
        it.items_cost_vnd,

        -- review (null = chưa phản hồi, KHÔNG phải 0)
        r.review_id,
        r.rating,
        r.review_comment,
        r.reviewed_at,

        -- cờ phân tích
        o.campaign_id is not null                                                        as is_campaign,
        o.order_status = 'delivered'                                                     as is_delivered,
        o.order_status = 'cancelled'                                                     as is_cancelled,
        s.shipment_id is not null                                                        as is_handed_over,
        -- is_late / is_on_time chỉ xác định cho đơn đã giao; còn lại null (không đưa vào mẫu số)
        if(s.delivered_at is not null, s.delivered_at > s.promised_at, null)             as is_late,
        if(s.delivered_at is not null, s.delivered_at <= s.promised_at, null)            as is_on_time,
        coalesce(s.shipment_status = 'in_transit' and s.promised_at < {{ snap }}, false) as is_overdue_backlog,
        r.review_id is not null                                                          as has_review,
        if(r.review_id is not null, r.rating <= 2, null)                                 as is_low_rating
    from o
    left join s using (order_id)
    left join r using (order_id)
    left join se using (seller_id)
    left join pay using (order_id)
    left join it using (order_id)
),

-- Repeat 30 ngày (cohort first delivered) — định nghĩa Thiên duyệt 18/12/2026:
--   t0 = delivered_at SỚM NHẤT của khách (đơn được giao đầu tiên);
--   đủ điều kiện quan sát khi t0 + 30 ngày <= snapshot;
--   repeat = khách có đơn KHÁC, không cancelled, đặt (ordered_at) trong (t0, t0 + 30 ngày].
delivered_orders as (
    select
        order_id,
        customer_id,
        delivered_at,
        row_number() over (partition by customer_id order by delivered_at, order_id) as delivered_seq
    from base
    where is_delivered
),

first_delivered as (
    select
        customer_id,
        order_id,
        delivered_at as t0
    from delivered_orders
    where delivered_seq = 1
),

repeat_flag as (
    select
        f.order_id,
        f.t0                                                                                    as first_delivered_at,
        datetime_add(f.t0, interval 30 day) <= {{ snap }}                                       as is_repeat_eligible_30d,
        logical_or(n.ordered_at > f.t0 and n.ordered_at <= datetime_add(f.t0, interval 30 day)) as has_next_30d
    from first_delivered as f
    left join base as n
        on n.customer_id = f.customer_id and n.order_id != f.order_id and not n.is_cancelled
    group by f.order_id, f.t0
)

select
    b.*,
    -- Trễ theo cohort ĐẶT (dùng khi phân tích theo tuần/tháng đặt, vd carrier trend):
    -- đơn đã giao → is_late; in_transit quá hạn (overdue backlog) → tính là trễ; in_transit chưa tới hạn → null.
    case
        when b.delivered_at is not null then b.is_late
        when b.is_overdue_backlog then true
    end                                                                   as is_late_incl_backlog,
    ds.delivered_seq                                                      as customer_delivered_seq,
    ds.delivered_seq = 1                                                  as is_first_delivered_order,
    rf.first_delivered_at,
    rf.is_repeat_eligible_30d,
    if(rf.is_repeat_eligible_30d, coalesce(rf.has_next_30d, false), null) as is_repeat_30d
from base as b
left join delivered_orders as ds using (order_id)
left join repeat_flag as rf using (order_id)
