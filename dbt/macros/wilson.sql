{#- Khoảng tin cậy Wilson 95% cho tỷ lệ k/n (ổn định hơn xấp xỉ chuẩn khi n nhỏ hoặc p gần 0/1).
    bound = 'low' | 'high'. n = 0 hoặc null → null.
    center = (p + z²/2n) / (1 + z²/n);  half = z·sqrt(p(1−p)/n + z²/4n²) / (1 + z²/n) -#}
{% macro wilson(k, n, bound) -%}
    {%- set z = var('wilson_z') -%}
    {%- set p = 'safe_divide(' ~ k ~ ', ' ~ n ~ ')' -%}
    {%- set denom = '(1 + ' ~ z ~ ' * ' ~ z ~ ' / ' ~ n ~ ')' -%}
    (safe_divide({{ p }} + {{ z }} * {{ z }} / (2 * {{ n }}), {{ denom }})
     {{ '-' if bound == 'low' else '+' }} safe_divide({{ z }} * sqrt({{ p }} * (1 - {{ p }}) / {{ n }} + {{ z }} * {{ z }} / (4 * {{ n }} * {{ n }})), {{ denom }}))
{%- endmacro %}
