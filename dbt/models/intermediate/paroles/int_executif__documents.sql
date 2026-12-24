-- Members of the executive behind each executive document of the corpus (source dila
-- of int_corpus_documents, hence without the speeches in a sitting of the Assemblée).
-- One row per document and member:
--   orateur     : a speaker of the document, member on that day (int_executif__membres);
--   institution : a communiqué with no person named as speaker, given to the holder of
--                 the office that day: Présidence → the President; Premier ministre and
--                 its services → the Prime Minister (Assemblée mandates); ministry of
--                 Foreign Affairs → the last speaker before that day with the quality
--                 "Ministre de l'Europe et des affaires étrangères". The minutes of the
--                 Council of Ministers (Secrétariat général du Gouvernement) are given
--                 to no one: only the ministers named in them count.
with documents as (
    select c.document_id as discours_id, c.jour, d.type_emetteur
    from {{ ref('int_corpus_documents') }} as c
    inner join {{ ref('stg_dila__discours') }} as d on d.discours_id = c.document_id
    where c.source = 'dila'
),

personnes as (
    select
        p.nom_recherche,
        arg_max(
            p.personne_id,
            exists (select 1 from {{ ref('stg_an__mandats') }} as g
                    where g.type_organe = 'GOUVERNEMENT' and g.acteur_ref = p.personne_id)
        ) as personne_id
    from {{ ref('int_personnes') }} as p
    group by p.nom_recherche
),

intervenants as (
    select
        i.discours_id,
        i.nom,
        i.qualite,
        coalesce(p.personne_id, 'dila:' || i.nom_recherche) as membre_id,
        regexp_matches(i.nom, '^(Présidence|Ministère|Secrétariat|Services|Gouvernement)\b') as institution
    from {{ ref('stg_dila__intervenants') }} as i
    left join personnes as p using (nom_recherche)
    where not i.journaliste
),

membres_du_jour as (
    select d.discours_id, m.membre_id, m.origine
    from documents as d
    inner join {{ ref('int_executif__membres') }} as m
        on m.debut <= d.jour and (m.fin is null or m.fin >= d.jour)
),

orateurs as (
    select distinct i.discours_id, i.membre_id, 'orateur' as attribution
    from intervenants as i
    inner join membres_du_jour as m using (discours_id, membre_id)
    where not i.institution
),

sans_orateur as (
    -- communiqués whose only speakers (if any) are institutions
    select d.*, (select any_value(i.nom) from intervenants as i
                 where i.discours_id = d.discours_id and i.institution) as institution
    from documents as d
    where not exists (select 1 from intervenants as i
                      where i.discours_id = d.discours_id and not i.institution)
),

premiers_ministres as (
    select acteur_ref as membre_id, date_debut, date_fin
    from {{ ref('stg_an__mandats') }}
    where type_organe = 'MINISTERE' and qualite = 'Premier ministre'
),

ministres_affaires_etrangeres as (
    select distinct d.date_prononciation as jour, i.membre_id
    from intervenants as i
    inner join {{ ref('stg_dila__discours') }} as d using (discours_id)
    where lower(i.qualite) = 'ministre de l''europe et des affaires étrangères'
),

institutions as (
    select s.discours_id, m.membre_id, 'institution' as attribution
    from sans_orateur as s
    inner join membres_du_jour as m using (discours_id)
    where m.origine = 'president'
        and (s.institution = 'Présidence de la République'
             or s.type_emetteur in ('Présidence de la République', 'Président de la République'))
    union all
    select s.discours_id, p.membre_id, 'institution'
    from sans_orateur as s
    inner join premiers_ministres as p
        on p.date_debut <= s.jour and (p.date_fin is null or p.date_fin >= s.jour)
    where s.institution = 'Services du Premier ministre'
        or s.type_emetteur in ('Premier ministre', 'Services du Premier ministre')
    union all
    select s.discours_id, (
        select arg_max(a.membre_id, a.jour) from ministres_affaires_etrangeres as a where a.jour <= s.jour
    ), 'institution'
    from sans_orateur as s
    where s.institution ilike 'Ministère%affaires étrangères'
        or s.type_emetteur = 'Ministère des affaires étrangères'
)

select discours_id, membre_id, attribution
from orateurs
union
select discours_id, membre_id, attribution
from institutions
where membre_id is not null
