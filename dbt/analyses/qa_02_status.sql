-- QA 02: order_status × shipment_status (kỳ vọng: processing/cancelled không có vận đơn; shipped ↔ in_transit; delivered ↔ delivered)
select o.order_status,
       coalesce(s.shipment_status, '(no shipment)') shipment_status,
       count(*) n_orders,
       countif(s.delivered_at is null and s.shipment_id is not null) n_delivered_at_null,
       countif(o.cancelled_at is not null) n_cancelled_at
from {{ source('raw','orders') }} o
left join {{ source('raw','shipments') }} s using(order_id)
group by 1, 2
order by 1, 2
