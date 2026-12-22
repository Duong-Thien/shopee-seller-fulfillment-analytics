-- Câu 4 / chart chính trang Executive: số đơn trễ (gồm overdue backlog) và % theo nhóm nguyên nhân.
-- Giữ đủ 5 nhóm, kể cả nhóm 0 đơn (chart hiển thị "Other = 0").
with codes as ({{ root_causes() }}
),

n as (
    select
        root_cause_code,
        count(*) as n_late_orders
    from {{ ref('int_late_classified') }}
    group by 1
)

select
    c.root_cause_code,
    c.root_cause,
    coalesce(n.n_late_orders, 0)                                                         as n_late_orders,
    safe_divide(coalesce(n.n_late_orders, 0), sum(coalesce(n.n_late_orders, 0)) over ()) as pct_of_late,
    c.sort_order
from codes as c
left join n using (root_cause_code)
