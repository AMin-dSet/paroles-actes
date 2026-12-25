-- How many members of the executive speak about each theme, month by month: members
-- with at least one executive document of the month that mentions the theme (as a
-- speaker, or as holder of the office that issued a communiqué), against the average
-- number of members in office that month (days in office / days, so that a change of
-- government does not count both teams). Breadth rather than volume: complements the
-- share of documents of mart_themes_mois (source dila). Experimental: see
-- docs/methodologie/themes_periodes.md.
{{ config(materialized='table') }}

with jours as (
    select date '2022-06-01' + cast(unnest(generate_series(0, date_diff('day', date '2022-06-01', current_date))) as integer) as jour
),

presence as (
    select distinct m.membre_id, j.jour
    from {{ ref('int_executif__membres') }} as m
    inner join jours as j on j.jour between m.debut and coalesce(m.fin, current_date)
),

effectif as (
    select
        date_trunc('month', jour)::date as mois,
        count(*) / count(distinct jour) as effectif_moyen
    from presence
    group by 1
),

documents as (
    select e.discours_id, e.membre_id, date_trunc('month', c.jour)::date as mois
    from {{ ref('int_executif__documents') }} as e
    inner join {{ ref('int_corpus_documents') }} as c
        on c.source = 'dila' and c.document_id = e.discours_id
),

actifs as (
    select mois, count(distinct membre_id) as n_membres_actifs
    from documents
    group by 1
),

par_theme as (
    select d.mois, t.theme_id, count(distinct d.membre_id) as n_membres_theme
    from documents as d
    inner join {{ ref('int_documents_themes') }} as t
        on t.source = 'dila' and t.document_id = d.discours_id
    group by all
)

select
    e.mois,
    th.theme_id,
    th.libelle as theme,
    coalesce(p.n_membres_theme, 0) as n_membres_theme,
    a.n_membres_actifs,
    e.effectif_moyen,
    coalesce(p.n_membres_theme, 0) / e.effectif_moyen as part
from effectif as e
inner join actifs as a using (mois)
cross join {{ ref('themes') }} as th
left join par_theme as p on p.mois = e.mois and p.theme_id = th.theme_id
