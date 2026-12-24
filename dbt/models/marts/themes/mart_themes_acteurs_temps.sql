-- Evolution of each theme for each actor: documents mentioning the theme and all
-- documents, per time step (pas): day for outlets, month for political families,
-- quarter for people. Only steps where the actor has documents: a missing step is an
-- absence of data, a zero is a real zero.
with documents as (
    select
        *,
        case type_acteur when 'media' then 'jour' when 'famille' then 'mois' else 'trimestre' end as pas,
        cast(case type_acteur
            when 'media' then jour
            when 'famille' then date_trunc('month', jour)
            else date_trunc('quarter', jour)
        end as date) as debut_pas
    from {{ ref('int_acteurs__documents') }}
),

totaux as (
    select type_acteur, acteur_id, periode, pas, debut_pas, count(*) as n_documents
    from documents
    group by all
),

par_theme as (
    select t.theme_id, d.type_acteur, d.acteur_id, d.periode, d.debut_pas, count(*) as n_documents_theme
    from {{ ref('int_acteurs__documents_themes') }} as t
    inner join documents as d using (type_acteur, acteur_id, periode, document_id)
    group by all
)

select
    th.theme_id,
    t.type_acteur,
    t.acteur_id,
    t.periode,
    t.pas,
    t.debut_pas,
    coalesce(p.n_documents_theme, 0) as n_documents_theme,
    t.n_documents
from totaux as t
cross join {{ ref('themes') }} as th
left join par_theme as p
    on t.type_acteur = p.type_acteur and t.acteur_id = p.acteur_id and t.periode = p.periode
    and t.debut_pas = p.debut_pas and th.theme_id = p.theme_id
