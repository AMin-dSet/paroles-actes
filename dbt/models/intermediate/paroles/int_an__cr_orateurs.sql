-- Speaker's role and parliamentary group on the day of the sitting, for each speech
-- paragraph with an identified person.
--   role: presidence (chairing the sitting: procedural, never counted as a group's
--         speech), gouvernement (minister, secretary of state, Prime Minister),
--         commission (rapporteur, committee chair: still a member of their group),
--         depute (any other identified speaker)
-- Group: the person's AN group membership (GP mandate) active on that day, not the
-- latest group of int_personnes. Ministers have none (they gave up their seat).
{{ config(materialized='table') }}

with paragraphes as (
    select
        i.*,
        lower(coalesce(i.orateur_qualite, '')) as qualite_min,
        lower(coalesce(i.orateur_nom, '')) as nom_min
    from {{ ref('stg_an__cr_interventions') }} as i
    where i.personne_id is not null
),

appartenances as (
    select
        m.acteur_ref as personne_id,
        m.organe_ref as groupe_ref,
        m.date_debut,
        m.date_fin
    from {{ ref('stg_an__mandats') }} as m
    inner join {{ ref('int_an__groupes') }} as g on m.organe_ref = g.groupe_ref
    where m.type_organe = 'GP'
)

select
    p.compte_rendu_uid,
    p.ordre_absolu_seance,
    p.jour_seance,
    p.personne_id,
    case
        when regexp_matches(p.nom_min, '^(m\.|mme)\s+(le|la)\s+présidente?$') then 'presidence'
        when regexp_matches(
            p.qualite_min, 'ministre|secrétaire d.état|garde des sceaux|haute?-commissaire'
        ) then 'gouvernement'
        when regexp_matches(p.qualite_min, 'rapporteu|présidente? de la commission') then 'commission'
        else 'depute'
    end as role,
    a.groupe_ref,
    g.groupe_label,
    p.interruption,
    p.nb_mots
from paragraphes as p
left join appartenances as a
    on p.personne_id = a.personne_id
    and p.jour_seance >= a.date_debut
    and (a.date_fin is null or p.jour_seance <= a.date_fin)
left join {{ ref('int_an__groupes') }} as g on a.groupe_ref = g.groupe_ref
qualify row_number() over (
    partition by p.compte_rendu_uid, p.ordre_absolu_seance order by a.date_debut desc
) = 1
