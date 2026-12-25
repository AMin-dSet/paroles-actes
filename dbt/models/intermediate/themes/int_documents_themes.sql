-- Which themes (seed themes) each document mentions: one row per document and
-- theme, when the theme's pattern matches the normalised text and its exclusion
-- pattern (if any) does not. Same rules for every source. The patterns are written
-- into the query when it is compiled (macro lire_seed).
-- depends_on: {{ ref('themes') }}
{{ config(materialized='table') }}

{%- set themes = lire_seed(
    'select theme_id, motif, exclusion from ' ~ ref('themes') ~ ' order by theme_id'
) %}

with themes_du_document as (
    select
        source,
        document_id,
        jour,
        mois,
        trimestre,
        groupe_ref,
        groupe_label,
        role,
        list_filter([
            {%- for t in themes %}
            case when regexp_matches(texte_norm, {{ litteral(t[1]) }})
                {%- if t[2] %} and not regexp_matches(texte_norm, {{ litteral(t[2]) }}){% endif %}
                then {{ litteral(t[0]) }} end{{ "," if not loop.last }}
            {%- endfor %}
        ], t -> t is not null) as themes
    from {{ ref('int_corpus_documents') }}
)

select
    source,
    document_id,
    jour,
    mois,
    trimestre,
    groupe_ref,
    groupe_label,
    role,
    unnest(themes) as theme_id
from themes_du_document
where array_length(themes) > 0
