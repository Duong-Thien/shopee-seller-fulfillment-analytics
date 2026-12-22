{#- Generic test: tổ hợp cột là khoá (không trùng). Trả dòng = FAIL. -#}
{% test unique_combination(model, columns) %}
select {{ columns | join(', ') }}, count(*) as n
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1
{% endtest %}
