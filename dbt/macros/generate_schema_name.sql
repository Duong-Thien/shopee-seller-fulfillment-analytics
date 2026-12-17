{#- Dùng đúng tên schema khai báo (Dan_Shopee_staging / Dan_Shopee_mart), không ghép tiền tố target.
    Chặn cứng mọi schema không bắt đầu bằng Dan_ để không ghi nhầm dataset người khác. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- set name = (custom_schema_name or target.schema) | trim -%}
    {%- if not name.startswith('Dan_') -%}
        {{ exceptions.raise_compiler_error("Schema '" ~ name ~ "' không bắt đầu bằng Dan_ — dừng.") }}
    {%- endif -%}
    {{ name }}
{%- endmacro %}
