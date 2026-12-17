-- Đối soát: số dòng và Σ gross/net/cost fct_order_items = raw order_items.
with m as (select count(*) n, sum(gross_item_vnd) g, sum(net_item_vnd) nt, sum(cost_item_vnd) c from {{ ref('fct_order_items') }}),
r as (select count(*) n, sum(gross_item_vnd) g, sum(net_item_vnd) nt, sum(cost_item_vnd) c from {{ source('raw', 'order_items') }})
select * from m, r where m.n != r.n or m.g != r.g or m.nt != r.nt or m.c != r.c
