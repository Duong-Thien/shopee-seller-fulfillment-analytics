-- Câu 9: số đơn trễ tránh được theo 2 kịch bản, đếm theo nhóm nguyên nhân (các nhóm loại trừ nhau → cộng không trùng).
-- Mỗi kịch bản có dòng "= Total" riêng; không cộng chéo 2 kịch bản.
with l as (
    select
        c.*,
        c.seller_id in (
            select seller_id from {{ ref('ana_seller_scorecard') }}
            where is_selected
        ) as is_selected_seller,
        c.route in (
            select route from {{ ref('ana_route_scorecard') }}
            where is_selected
        ) as is_selected_route
    from {{ ref('int_late_classified') }} as c
),

comp as (
    select
        countif(is_selected_seller and root_cause_code = 'c') as a_sellers,
        countif(is_selected_route and root_cause_code = 'a')  as a_routes,
        countif(root_cause_code = 'a')                        as b_carrier,
        countif(root_cause_code = 'b')                        as b_sla,
        count(*)                                              as n_late_total
    from l
),

rows_ as (
    select
        'A. 10 sellers + 3 routes' as scenario,
        '10 sellers (group c)'     as component,
        a_sellers                  as n_late_avoidable,
        1                          as row_order,
        n_late_total
    from comp
    union all
    select
        'A. 10 sellers + 3 routes',
        '3 routes (group a)',
        a_routes,
        2,
        n_late_total
    from comp
    union all
    select
        'A. 10 sellers + 3 routes',
        '= Total',
        a_sellers + a_routes,
        3,
        n_late_total
    from comp
    union all
    select
        'B. Carrier_B off BD/CT + intra-city SLA 4 days',
        'Carrier_B BD/CT (group a)',
        b_carrier,
        1,
        n_late_total
    from comp
    union all
    select
        'B. Carrier_B off BD/CT + intra-city SLA 4 days',
        'Intra-city SLA 4d (group b)',
        b_sla,
        2,
        n_late_total
    from comp
    union all
    select
        'B. Carrier_B off BD/CT + intra-city SLA 4 days',
        '= Total',
        b_carrier + b_sla,
        3,
        n_late_total
    from comp
)

select
    scenario,
    component,
    n_late_avoidable,
    row_order,
    n_late_total,
    safe_divide(n_late_avoidable, n_late_total) as pct_of_late
from rows_
