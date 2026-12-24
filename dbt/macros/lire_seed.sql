{# Rows of a seed at compile time, to write its patterns as constants in the SQL: DuckDB
   compiles a constant regular expression once, but one read from a joined table again for
   every row (int_documents_themes: 9 minutes with a join, 14 seconds with constants).
   Empty while dbt only parses the project. #}
{% macro lire_seed(requete) -%}
{%- if execute -%}
{{ return(run_query(requete).rows) }}
{%- else -%}
{{ return([]) }}
{%- endif -%}
{%- endmacro %}

{# SQL string literal #}
{% macro litteral(valeur) -%}
'{{ valeur | replace("'", "''") }}'
{%- endmacro %}
