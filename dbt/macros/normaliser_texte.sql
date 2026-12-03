{# Lowercase, strip accents, unify apostrophes and spaces: used on both sides
   of a name match (people and article texts) so they are normalised the same way. #}
{% macro normaliser_texte(expr) -%}
regexp_replace(strip_accents(lower(replace({{ expr }}, '’', ''''))), '\s+', ' ', 'g')
{%- endmacro %}
