-- Which themes (seed themes) each document mentions: one row per document and
-- theme, when the theme's pattern matches the normalised text and its exclusion
-- pattern (if any) does not. Same rules for every source.
{{ config(materialized='table') }}

select
    d.source,
    d.document_id,
    d.jour,
    d.mois,
    d.trimestre,
    d.groupe_ref,
    d.groupe_label,
    d.role,
    t.theme_id
from {{ ref('int_corpus_documents') }} as d
inner join {{ ref('themes') }} as t
    on regexp_matches(d.texte_norm, t.motif)
    and (t.exclusion is null or not regexp_matches(d.texte_norm, t.exclusion))
