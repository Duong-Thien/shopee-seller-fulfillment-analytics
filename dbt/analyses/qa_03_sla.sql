-- QA 03: SLA cam kết = promised_at − ordered_at, theo nội tỉnh (origin_city = delivery_city) / liên tỉnh
select if(se.origin_city = o.delivery_city, 'intra_city', 'inter_city') route_type,
       round(datetime_diff(s.promised_at, o.ordered_at, second) / 86400, 3) sla_days,
       count(*) n_shipments
from {{ source('raw','shipments') }} s
join {{ source('raw','orders') }} o using(order_id)
join {{ source('raw','sellers') }} se using(seller_id)
group by 1, 2
order by 1, 2
