{# Bound of the 95 % Wilson confidence interval of a proportion k / n.
   borne: 'bas' or 'haut'. Null when n = 0. #}
{% macro wilson(k, n, borne) -%}
(
    ({{ k }})::double / nullif({{ n }}, 0) + 1.96 * 1.96 / (2 * nullif({{ n }}, 0))
    {{ '-' if borne == 'bas' else '+' }} 1.96 * sqrt(
        (({{ k }})::double / nullif({{ n }}, 0)) * (1 - ({{ k }})::double / nullif({{ n }}, 0))
        / nullif({{ n }}, 0)
        + 1.96 * 1.96 / (4 * nullif({{ n }}, 0)::double * nullif({{ n }}, 0))
    )
) / (1 + 1.96 * 1.96 / nullif({{ n }}, 0))
{%- endmacro %}
