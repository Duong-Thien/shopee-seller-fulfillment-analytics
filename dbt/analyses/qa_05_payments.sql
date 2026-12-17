-- QA 05a: số dòng payment / đơn (1:N → phải gom về cấp đơn trước khi join)
with per_order as (
  select o.order_id, o.order_status, count(p.payment_id) n_pay,
         countif(p.payment_type='charge' and p.payment_status='success') n_charge_ok,
         countif(p.payment_type='charge' and p.payment_status='failed') n_charge_failed,
         countif(p.payment_type='charge' and p.payment_status='pending') n_charge_pending,
         countif(p.payment_type='refund' and p.payment_status='success') n_refund_ok,
         sum(if(p.payment_type='charge' and p.payment_status='success', p.amount_vnd, 0)) charge_ok_vnd,
         sum(if(p.payment_type='refund' and p.payment_status='success', p.amount_vnd, 0)) refund_ok_vnd,
         any_value(o.customer_due_vnd) due
  from {{ source('raw','orders') }} o left join {{ source('raw','payments') }} p using(order_id)
  group by 1, 2
)
select order_status, count(*) n_orders,
       countif(n_pay = 0) no_payment, countif(n_pay = 1) one_payment, countif(n_pay >= 2) multi_payment, max(n_pay) max_pay,
       countif(n_charge_ok = 0) no_charge_ok, countif(n_charge_ok > 1) charge_ok_gt1,
       countif(n_charge_failed > 0) has_failed, countif(n_charge_pending > 0) has_pending, countif(n_refund_ok > 0) has_refund_ok,
       countif(n_charge_ok = 1 and charge_ok_vnd != due) charge_ne_due,
       countif(refund_ok_vnd > charge_ok_vnd) refund_gt_charge,
       countif(refund_ok_vnd > 0 and refund_ok_vnd = charge_ok_vnd) full_refund
from per_order group by 1 order by 1;

-- QA 05b: payment theo type × status × refund_reason
select payment_type, payment_status, coalesce(refund_reason, '(null)') refund_reason, payment_method is null method_null,
       count(*) n, sum(amount_vnd) amount_vnd, countif(amount_vnd <= 0) non_positive, countif(currency != 'VND') non_vnd
from {{ source('raw','payments') }} group by 1, 2, 3, 4 order by 1, 2, 3
