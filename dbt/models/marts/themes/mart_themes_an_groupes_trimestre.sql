-- Who carries each theme in the Assemblée, quarter by quarter: for each group (on
-- the day of the speech) and theme, the share of the group's speech paragraphs that
-- mention the theme. Ministers are a separate row ('Gouvernement').
with docs as (
    select
        trimestre,
        case when role = 'gouvernement' then 'GOUVERNEMENT' else groupe_ref end as groupe_ref,
        case when role = 'gouvernement' then 'Gouvernement' else groupe_label end as groupe_label,
        document_id
    from {{ ref('int_corpus_documents') }}
    where source = 'an_seance'
),

totaux as (
    select trimestre, groupe_ref, any_value(groupe_label) as groupe_label, count(*) as n_paragraphes
    from docs
    where groupe_ref is not null
    group by all
),

par_theme as (
    select
        trimestre,
        case when role = 'gouvernement' then 'GOUVERNEMENT' else groupe_ref end as groupe_ref,
        theme_id,
        count(*) as n_paragraphes_theme
    from {{ ref('int_documents_themes') }}
    where source = 'an_seance'
    group by all
)

select
    t.trimestre,
    t.groupe_ref,
    t.groupe_label,
    th.theme_id,
    th.libelle as theme,
    coalesce(p.n_paragraphes_theme, 0) as n_paragraphes_theme,
    t.n_paragraphes,
    coalesce(p.n_paragraphes_theme, 0) / t.n_paragraphes as part,
    t.n_paragraphes >= {{ var('min_paragraphes_trimestre', 200) }} as donnees_suffisantes
from totaux as t
cross join {{ ref('themes') }} as th
left join par_theme as p
    on t.trimestre = p.trimestre and t.groupe_ref = p.groupe_ref and th.theme_id = p.theme_id
