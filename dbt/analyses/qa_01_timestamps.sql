-- QA 01: luật thời gian. Mỗi dòng = 1 luật, n_violations = số dòng vi phạm, n_scope = số dòng được kiểm.
{% set snap = "DATETIME '" ~ var('snapshot_at') ~ "'" %}
with o as (select * from {{ source('raw','orders') }}),
s as (select * from {{ source('raw','shipments') }}),
p as (select * from {{ source('raw','payments') }}),
r as (select * from {{ source('raw','reviews') }})
select 'orders.ordered_at ngoài kỳ 01/01–30/06' rule_name, countif(date(ordered_at) not between '{{ var("period_start") }}' and '{{ var("period_end") }}') n_violations, count(*) n_scope from o
union all select 'orders.ordered_at > snapshot', countif(ordered_at > {{ snap }}), count(*) from o
union all select 'orders.cancelled_at > snapshot', countif(cancelled_at > {{ snap }}), countif(cancelled_at is not null) from o
union all select 'shipments.delivered_at > snapshot', countif(delivered_at > {{ snap }}), countif(delivered_at is not null) from s
union all select 'shipments.handed_over_at > snapshot', countif(handed_over_at > {{ snap }}), count(*) from s
union all select 'payments.payment_at > snapshot', countif(payment_at > {{ snap }}), count(*) from p
union all select 'reviews.reviewed_at > snapshot', countif(reviewed_at > {{ snap }}), count(*) from r
union all select 'shipments.promised_at > snapshot (hợp lệ, chỉ đếm)', countif(promised_at > {{ snap }}), count(*) from s
union all select 'ordered_at > confirmed_at', countif(o.ordered_at > s.confirmed_at), count(*) from s join o using(order_id)
union all select 'confirmed_at > handed_over_at', countif(confirmed_at > handed_over_at), count(*) from s
union all select 'handed_over_at > delivered_at', countif(handed_over_at > delivered_at), countif(delivered_at is not null) from s
union all select 'promised_at <= ordered_at', countif(s.promised_at <= o.ordered_at), count(*) from s join o using(order_id)
union all select 'cancelled_at có nhưng status ≠ cancelled', countif(cancelled_at is not null and order_status != 'cancelled'), countif(cancelled_at is not null) from o
union all select 'status = cancelled nhưng thiếu cancelled_at', countif(order_status = 'cancelled' and cancelled_at is null), countif(order_status = 'cancelled') from o
union all select 'cancelled_at < ordered_at', countif(cancelled_at < ordered_at), countif(cancelled_at is not null) from o
union all select 'reviewed_at < delivered_at', countif(r.reviewed_at < s.delivered_at), count(*) from r join s using(order_id)
union all select 'payment_at < ordered_at', countif(p.payment_at < o.ordered_at), count(*) from p join o using(order_id)
union all select 'refund trước charge success đầu tiên của đơn', countif(p.payment_type='refund' and p.payment_at < fc.first_charge), countif(p.payment_type='refund')
  from p left join (select order_id, min(payment_at) first_charge from p where payment_type='charge' and payment_status='success' group by 1) fc using(order_id)
order by 1
