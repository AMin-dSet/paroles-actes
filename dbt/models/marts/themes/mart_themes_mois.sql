-- Attention to each theme, month by month, in each source: share of the source's
-- documents of the month that mention the theme. Sources differ in nature and size
-- (a speech paragraph, a video title, a vote): compare the shape of the curves and
-- their timing across sources, not their levels.
with totaux as (
    select source, mois, count(*) as n_documents
    from {{ ref('int_corpus_documents') }}
    group by all
),

par_theme as (
    select source, mois, theme_id, count(*) as n_documents_theme
    from {{ ref('int_documents_themes') }}
    group by all
)

select
    t.source,
    t.mois,
    th.theme_id,
    th.libelle as theme,
    coalesce(p.n_documents_theme, 0) as n_documents_theme,
    t.n_documents,
    coalesce(p.n_documents_theme, 0) / t.n_documents as part,
    t.n_documents >= {{ var('min_documents_mois', 30) }} as donnees_suffisantes
from totaux as t
cross join {{ ref('themes') }} as th
left join par_theme as p
    on t.source = p.source and t.mois = p.mois and th.theme_id = p.theme_id
