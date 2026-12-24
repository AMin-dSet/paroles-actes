-- Room given to each theme by each actor (outlet, political family, person) over a
-- period: share of the actor's documents that mention the theme, with its 95 % Wilson
-- interval. Compare actors of the same type and period only: an article and a speech
-- paragraph are not the same unit. Read with mart_themes_acteurs_temps (evolution).
with totaux as (
    select type_acteur, acteur_id, periode, count(*) as n_documents, min(jour) as debut, max(jour) as fin
    from {{ ref('int_acteurs__documents') }}
    group by all
),

par_theme as (
    select theme_id, type_acteur, acteur_id, periode, count(*) as n_documents_theme
    from {{ ref('int_acteurs__documents_themes') }}
    group by all
)

select
    th.theme_id,
    t.type_acteur,
    t.acteur_id,
    t.periode,
    t.debut,
    t.fin,
    coalesce(p.n_documents_theme, 0) as n_documents_theme,
    t.n_documents,
    coalesce(p.n_documents_theme, 0) / t.n_documents as part,
    {{ wilson('coalesce(p.n_documents_theme, 0)', 't.n_documents', 'bas') }} as ic95_bas,
    {{ wilson('coalesce(p.n_documents_theme, 0)', 't.n_documents', 'haut') }} as ic95_haut,
    t.n_documents >= {{ var('min_documents_acteur', 100) }} as donnees_suffisantes
from totaux as t
cross join {{ ref('themes') }} as th
left join par_theme as p
    on t.type_acteur = p.type_acteur and t.acteur_id = p.acteur_id
    and t.periode = p.periode and th.theme_id = p.theme_id
