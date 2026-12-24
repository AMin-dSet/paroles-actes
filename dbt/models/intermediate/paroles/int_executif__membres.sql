-- Members of the executive and their time in office, to count how many of them speak
-- about a theme. One row per member and stint (membre_id: Assemblée id when the
-- person is in int_personnes, else 'dila:' + normalised name). Three origins:
--   an        : government mandates of the Assemblée repository (AMO20, type
--               GOUVERNEMENT). When a government ends (ten mandates or more closing
--               the same day), its mandates are extended until the next government
--               enters (ten mandates or more starting the same day; the Prime Minister
--               is filed earlier, alone), at most 35 days: caretaker ministers keep
--               speaking meanwhile.
--   dila      : speakers of the discours publics collection with a French ministerial
--               quality on days no mandate of theirs covers (AMO20 misses some
--               ministers), from the first to the last of those days. Former ministers
--               and foreign ones (quality naming a country) are left out.
--   president : the speaker with the quality "Président de la République", from the
--               first appearance in the whole collection; the latest one stays in office.
with personnes as (
    -- one id per normalised name; a homonym holding a government mandate wins
    select
        p.nom_recherche,
        arg_max(
            p.personne_id,
            exists (select 1 from {{ ref('stg_an__mandats') }} as g
                    where g.type_organe = 'GOUVERNEMENT' and g.acteur_ref = p.personne_id)
        ) as personne_id,
        arg_max(p.nom_complet, p.personne_id) as nom_complet
    from {{ ref('int_personnes') }} as p
    group by p.nom_recherche
),

mandats as (
    select acteur_ref as membre_id, date_debut, date_fin
    from {{ ref('stg_an__mandats') }}
    where type_organe = 'GOUVERNEMENT'
),

fins_de_gouvernement as (
    select date_fin from mandats where date_fin is not null group by date_fin having count(*) >= 10
),

entrees_de_gouvernement as (
    select date_debut from mandats group by date_debut having count(*) >= 10
),

an as (
    select
        m.membre_id,
        m.date_debut as debut,
        case
            when m.date_fin in (select date_fin from fins_de_gouvernement)
                then least(
                    m.date_fin + 35,
                    coalesce(
                        (select min(e.date_debut) from entrees_de_gouvernement as e
                         where e.date_debut > m.date_fin) - 1,
                        m.date_fin + 35
                    )
                )
            else m.date_fin
        end as fin
    from mandats as m
),

orateurs as (
    select
        d.date_prononciation as jour,
        coalesce(p.personne_id, 'dila:' || i.nom_recherche) as membre_id,
        coalesce(p.nom_complet, i.nom) as nom_complet,
        i.qualite
    from {{ ref('stg_dila__intervenants') }} as i
    inner join {{ ref('stg_dila__discours') }} as d using (discours_id)
    left join personnes as p using (nom_recherche)
    where not i.journaliste and i.qualite is not null
),

ministres_dila as (
    select o.*
    from orateurs as o
    where o.jour >= date '2022-06-01'  -- window of int_corpus_documents
        and regexp_matches(
            lower(o.qualite),
            '(^|, |; | et )(ministre|secr.taire d..tat|premier ministre|premi.re ministre|garde des sceaux|porte.parole du gouvernement)'
        )
        and not regexp_matches(lower(o.qualite), '\b(ancien|ancienne)\b')
        -- foreign office holders: "Premier ministre de Belgique", "Ministre fédérale allemande…"
        and not regexp_matches(o.qualite, '\bd(e |'')[A-Z]')
        and not regexp_matches(lower(o.qualite), 'f.d.ral|allemand|britannique|belge|italien|espagnol|am.ricain|ukrainien|polonais|n.erlandais')
        and not exists (
            select 1 from an as a
            where a.membre_id = o.membre_id and a.debut <= o.jour and (a.fin is null or a.fin >= o.jour)
        )
)

select membre_id, any_value(nom_complet) as nom_complet, debut, fin, origine
from (
    select a.membre_id, p.nom_complet, a.debut, a.fin, 'an' as origine
    from an as a
    left join {{ ref('int_personnes') }} as p on p.personne_id = a.membre_id
    union all
    select membre_id, any_value(nom_complet), min(jour), max(jour), 'dila'
    from ministres_dila
    group by membre_id
    union all
    select membre_id, nom_complet, debut, case when debut = max(debut) over () then null else fin end,
        'president'
    from (
        select membre_id, any_value(nom_complet) as nom_complet, min(jour) as debut, max(jour) as fin
        from orateurs
        where qualite = 'Président de la République'
        group by membre_id
    )
    where fin >= date '2022-06-01' or debut = (select max(jour) from orateurs where qualite = 'Président de la République')
)
group by membre_id, debut, fin, origine
