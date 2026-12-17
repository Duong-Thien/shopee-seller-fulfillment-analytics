-- Đối soát: Σ amount và số dòng fct_payments = raw; net captured ở fct_orders = Σ charge success − Σ refund success raw.
with raw as (
  select count(*) n, sum(amount_vnd) amt,
         sum(case when payment_status != 'success' then 0
                  when payment_type = 'charge' then amount_vnd else -amount_vnd end) net
  from {{ source('raw', 'payments') }}
),
fp as (select count(*) n, sum(amount_vnd) amt, sum(signed_amount_vnd) net from {{ ref('fct_payments') }}),
fo as (select sum(net_captured_vnd) net from {{ ref('fct_orders') }})
select * from raw, fp, fo
where raw.n != fp.n or raw.amt != fp.amt or raw.net != fp.net or raw.net != fo.net
