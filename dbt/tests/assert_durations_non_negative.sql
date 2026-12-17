-- Thời lượng không âm; SLA chỉ 3 hoặc 5 ngày (đã QA ở qa_03).
select order_id from {{ ref('fct_orders') }}
where confirm_hours < 0 or processing_hours < 0 or transit_hours < 0
   or (sla_days is not null and sla_days not in (3, 5))
   or (is_intra_city and sla_days != 3) or (not is_intra_city and sla_days != 5)
