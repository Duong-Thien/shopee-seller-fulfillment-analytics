-- Đối soát: số đơn, Σ gross, Σ discount, Σ customer_due của fct_orders phải bằng raw. Trả dòng = FAIL.
with m as (
  select count(*) n, sum(gross_merchandise_vnd) gross, sum(item_discount_vnd) disc, sum(customer_due_vnd) due
  from {{ ref('fct_orders') }}
), r as (
  select count(*) n, sum(gross_merchandise_vnd) gross, sum(item_discount_vnd) disc, sum(customer_due_vnd) due
  from {{ source('raw', 'orders') }}
)
select * from m, r
where m.n != r.n or m.gross != r.gross or m.disc != r.disc or m.due != r.due
