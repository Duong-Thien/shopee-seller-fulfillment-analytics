-- Đối soát bảng ana_* với fct_orders: tổng trên bảng phân tích phải bằng tổng trên mart. Trả dòng = FAIL.
with f as (
  select
    count(*)                                                 as n_orders,
    countif(is_delivered)                                    as n_delivered,
    countif(is_cancelled)                                    as n_cancelled,
    sum(gross_merchandise_vnd)                               as gmv,
    sum(if(is_delivered, gross_merchandise_vnd, 0))          as delivered_gmv,
    sum(net_captured_vnd)                                    as net_captured,
    countif(is_late_incl_backlog)                            as n_late_incl_backlog,
    countif(is_late_incl_backlog is not null)                as n_resolved,
    countif(is_delivered and is_late)                        as n_late_delivered,
    count(distinct customer_id)                              as n_customers,
    countif(is_first_delivered_order)                        as n_first_delivered
  from {{ ref('fct_orders') }}
),
checks as (
  select 'monthly_trend.orders'      as chk, (select sum(orders_placed) from {{ ref('ana_monthly_trend') }})   as got, n_orders as expected from f
  union all select 'monthly_trend.delivered_gmv', (select sum(delivered_gmv_vnd) from {{ ref('ana_monthly_trend') }}), delivered_gmv from f
  union all select 'monthly_trend.cancelled', (select sum(cancelled_orders) from {{ ref('ana_monthly_trend') }}), n_cancelled from f
  union all select 'campaign_month.orders', (select sum(n_orders) from {{ ref('ana_campaign_month') }}), n_orders from f
  union all select 'campaign_month.gmv', (select sum(gmv_vnd) from {{ ref('ana_campaign_month') }}), gmv from f
  union all select 'cash_recon.orders', (select sum(n_orders) from {{ ref('ana_cash_reconciliation') }}), n_orders from f
  union all select 'cash_recon.net_captured', (select sum(net_captured_vnd) from {{ ref('ana_cash_reconciliation') }}), net_captured from f
  union all select 'carrier_weekly.resolved', (select sum(n_resolved) from {{ ref('ana_carrier_weekly') }}), n_resolved from f
  union all select 'carrier_weekly.late', (select sum(n_late) from {{ ref('ana_carrier_weekly') }}), n_late_incl_backlog from f
  union all select 'carrier_route_month.late', (select sum(n_late) from {{ ref('ana_carrier_route_month') }}), n_late_incl_backlog from f
  union all select 'rating_by_late.delivered', (select sum(n_delivered) from {{ ref('ana_rating_by_late') }}), n_delivered from f
  union all select 'repeat_contribution.customers', (select sum(n_customers) from {{ ref('ana_repeat_contribution') }}), n_customers from f
  union all select 'repeat_contribution.delivered_gmv', (select sum(delivered_gmv_vnd) from {{ ref('ana_repeat_contribution') }}), delivered_gmv from f
  union all select 'repeat_cohort.customers', (select sum(n_customers) from {{ ref('ana_repeat_cohort') }}), n_first_delivered from f
  union all select 'seller_scorecard.orders', (select sum(n_orders) from {{ ref('ana_seller_scorecard') }}), n_orders from f
  union all select 'seller_scorecard.delivered', (select sum(n_delivered) from {{ ref('ana_seller_scorecard') }}), n_delivered from f
  union all select 'seller_scorecard.late', (select sum(n_late) from {{ ref('ana_seller_scorecard') }}), n_late_delivered from f
  union all select 'route_scorecard.delivered', (select sum(n_delivered) from {{ ref('ana_route_scorecard') }}), n_delivered from f
  union all select 'route_scorecard.late', (select sum(n_late) from {{ ref('ana_route_scorecard') }}), n_late_delivered from f
  union all select 'late_root_cause.late', (select sum(n_late_orders) from {{ ref('ana_late_root_cause') }}), n_late_incl_backlog from f
  union all select 'late_root_cause_month.late', (select sum(n_late_orders) from {{ ref('ana_late_root_cause_month') }}), n_late_incl_backlog from f
  union all select 'q9.late_total', (select max(n_late_total) from {{ ref('ana_q9_scenarios') }}), n_late_incl_backlog from f
  union all select 'seller_month.orders', (select sum(n_orders) from {{ ref('ana_seller_month') }}), n_orders from f
  union all select 'seller_month.late', (select sum(n_late) from {{ ref('ana_seller_month') }}), n_late_delivered from f
  union all select 'seller_month.delivered_gmv', (select sum(delivered_gmv_vnd) from {{ ref('ana_seller_month') }}), delivered_gmv from f
  union all select 'category_mix.orders', (select sum(n_orders) from {{ ref('ana_category_mix') }}), n_orders from f
  union all select 'category_mix.item_gmv', (select sum(item_gmv_vnd) from {{ ref('ana_category_mix') }}), gmv from f
  union all select 'category_mix.late', (select sum(n_late) from {{ ref('ana_category_mix') }}), n_late_delivered from f
  union all select 'campaign_promo.orders', (select sum(n_orders) from {{ ref('ana_campaign_promo') }}), n_orders from f
  union all select 'campaign_promo.gmv', (select sum(gmv_vnd) from {{ ref('ana_campaign_promo') }}), gmv from f
  union all select 'customer_orders.customers', (select sum(n_customers) from {{ ref('ana_customer_orders') }}), n_customers from f
  union all select 'customer_orders.orders', (select sum(n_orders) from {{ ref('ana_customer_orders') }}), n_orders from f
  union all select 'commercial_checks.item_vs_order', (select n_exceptions from {{ ref('ana_commercial_checks') }} where sort_order = 1), 0 from f
  -- cấu trúc kết quả
  union all select 'seller_scorecard.n_sellers', (select count(*) from {{ ref('ana_seller_scorecard') }}), (select count(*) from {{ ref('dim_seller') }}) from f
  union all select 'seller_scorecard.n_slow', (select countif(is_slow_processing) from {{ ref('ana_seller_scorecard') }}), 18 from f
  union all select 'seller_scorecard.n_selected', (select countif(is_selected) from {{ ref('ana_seller_scorecard') }}), {{ var('top_sellers') }} from f
  union all select 'route_scorecard.n_selected', (select countif(is_selected) from {{ ref('ana_route_scorecard') }}), {{ var('top_routes') }} from f
  union all select 'late_root_cause.n_groups', (select count(*) from {{ ref('ana_late_root_cause') }}), 5 from f
  union all select 'q9.totals', (select sum(if(component = '= Total', n_late_avoidable, -n_late_avoidable)) from {{ ref('ana_q9_scenarios') }}), 0 from f
)
select * from checks where got is null or got != expected
