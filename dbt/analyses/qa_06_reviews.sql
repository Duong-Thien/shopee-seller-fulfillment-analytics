-- QA 06: review chỉ cho đơn delivered; comment null theo rating
select o.order_status, coalesce(s.shipment_status,'(none)') shipment_status, r.rating,
       count(*) n_reviews, countif(r.comment is null) comment_null,
       string_agg(distinct coalesce(r.comment, '(null)'), ', ') comments
from {{ source('raw','reviews') }} r
join {{ source('raw','orders') }} o using(order_id)
left join {{ source('raw','shipments') }} s using(order_id)
group by 1, 2, 3 order by 1, 2, 3
