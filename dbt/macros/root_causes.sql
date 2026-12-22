{#- Danh mục nhóm nguyên nhân trễ (mã, nhãn, thứ tự). Dùng chung cho ana_late_root_cause(_month). -#}
{% macro root_causes() -%}
  select * from unnest([
    struct('a' as root_cause_code, 'Carrier_B to Binh Duong/Can Tho (from 01/04)' as root_cause, 1 as sort_order),
    struct('b', 'Intra-city SLA 3d (on time if SLA = 4d)', 2),
    struct('c', 'Slow seller (18) & processing > P90', 3),
    struct('d', 'Campaign day', 4),
    struct('e', 'Other', 5)
  ])
{%- endmacro %}
