-- Đối soát KPI: SQL trên mart, cùng định nghĩa và cùng bộ lọc với measure DAX (docs/kpi_reconciliation.md).
-- Lát cắt: tháng 3 × Carrier_B. Ngày lọc theo đúng quan hệ DAX dùng:
--   Orders / GMV / Cancellation → ordered_date (quan hệ active)
--   On-time / 30-day repeat     → delivered_date (USERELATIONSHIP)
--   Net captured cash           → payment_date (USERELATIONSHIP); fct_payments KHÔNG nối dim_carrier → bộ lọc carrier không áp.
-- Chạy: dbt compile --select kpi_reconciliation rồi chạy SQL trong target/compiled (chỉ đọc).
with f as (select * from {{ ref('fct_orders') }}),
p as (select * from {{ ref('fct_payments') }}),
scopes as (
  select 'all' as scope, cast(null as int64) as m, cast(null as string) as c union all
  select 'mar_carrierB', 3, 'Carrier_B_SIM' union all
  select 'mar_only', 3, null
)
select
  s.scope,
  (select count(*) from f
    where (s.m is null or extract(month from ordered_date) = s.m) and (s.c is null or carrier = s.c))            as orders,
  (select sum(if(is_delivered, gross_merchandise_vnd, 0)) from f
    where (s.m is null or extract(month from ordered_date) = s.m) and (s.c is null or carrier = s.c))            as delivered_gmv,
  (select safe_divide(countif(is_on_time), countif(is_delivered)) from f
    where (s.m is null or extract(month from delivered_date) = s.m) and (s.c is null or carrier = s.c))          as on_time_rate,
  (select countif(is_on_time) from f
    where (s.m is null or extract(month from delivered_date) = s.m) and (s.c is null or carrier = s.c))          as on_time_num,
  (select countif(is_delivered) from f
    where (s.m is null or extract(month from delivered_date) = s.m) and (s.c is null or carrier = s.c))          as on_time_den,
  (select safe_divide(countif(is_cancelled), count(*)) from f
    where (s.m is null or extract(month from ordered_date) = s.m) and (s.c is null or carrier = s.c))            as cancellation_rate,
  (select countif(is_cancelled) from f
    where (s.m is null or extract(month from ordered_date) = s.m) and (s.c is null or carrier = s.c))            as cancelled,
  (select sum(signed_amount_vnd) from p
    where (s.m is null or extract(month from payment_date) = s.m))                                               as net_captured_cash,
  (select safe_divide(countif(is_repeat_30d), countif(is_repeat_eligible_30d)) from f
    where (s.m is null or extract(month from delivered_date) = s.m) and (s.c is null or carrier = s.c))          as repeat_rate_30d,
  (select countif(is_repeat_30d) from f
    where (s.m is null or extract(month from delivered_date) = s.m) and (s.c is null or carrier = s.c))          as repeat_num,
  (select countif(is_repeat_eligible_30d) from f
    where (s.m is null or extract(month from delivered_date) = s.m) and (s.c is null or carrier = s.c))          as repeat_den
from scopes s
order by s.scope
