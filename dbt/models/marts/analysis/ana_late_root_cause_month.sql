-- Câu 4: nhóm nguyên nhân trễ theo tháng đặt (chỉ các tổ hợp có đơn).
with codes as ({{ root_causes() }})
select
  l.ordered_month,
  l.root_cause_code,
  c.root_cause,
  count(*)                                                   as n_late_orders
from {{ ref('int_late_classified') }} l
join codes c using (root_cause_code)
group by 1, 2, 3
