-- Every public vote of int_elus__scrutins held while a deputy was sitting, with what they
-- did. position: null when they did not take part, which has many causes (elsewhere,
-- abroad, on leave...) and says nothing of their opinion. On a motion of censure only the
-- votes in favour are recorded: null means "did not vote for it".
-- position_groupe: position of the majority of their group that day, among those who voted
-- (int_an__positions_groupe); null for members outside any group or when too few voted. On a
-- motion of censure: 'pour' when more than half of the members of the group voted for it,
-- 'pas_pour' otherwise.
-- ecart: took part, and otherwise than the majority of their group.
{{ config(materialized='table') }}

with sieges as (
    select personne_id, date_debut, coalesce(date_fin, date '9999-12-31') as date_fin
    from {{ ref('int_elus__sieges') }}
),

groupes as (
    select
        acteur_ref as personne_id,
        organe_ref as groupe_ref,
        date_debut,
        coalesce(date_fin, date '9999-12-31') as date_fin
    from {{ ref('stg_an__mandats') }}
    where type_organe = 'GP' and legislature in (16, 17)
),

attendus as (
    select distinct e.personne_id, s.scrutin_uid, s.date_scrutin, s.type_scrutin
    from {{ ref('int_elus') }} as e
    inner join sieges as g using (personne_id)
    inner join {{ ref('int_elus__scrutins') }} as s
        on s.date_scrutin between g.date_debut and g.date_fin
),

-- the day someone changes group, the new one
groupes_du_jour as (
    select a.personne_id, a.scrutin_uid, arg_max(g.groupe_ref, g.date_debut) as groupe_ref
    from attendus as a
    inner join groupes as g
        on a.personne_id = g.personne_id and a.date_scrutin between g.date_debut and g.date_fin
    group by a.personne_id, a.scrutin_uid
),

votes as (
    select
        a.personne_id,
        a.scrutin_uid,
        a.date_scrutin,
        a.type_scrutin,
        coalesce(nullif(v.groupe_ref, 'PO0'), g.groupe_ref) as groupe_ref,
        -- "non votant" on a motion of censure: the president of the sitting, or a minister
        if(a.type_scrutin = 'motion_censure' and v.position = 'non_votant', null, v.position) as position,
        coalesce(v.par_delegation, false) as par_delegation
    from attendus as a
    left join {{ ref('stg_an__votes') }} as v
        on a.scrutin_uid = v.scrutin_uid and a.personne_id = v.acteur_ref
    left join groupes_du_jour as g
        on a.scrutin_uid = g.scrutin_uid and a.personne_id = g.personne_id
),

positions as (
    select
        p.scrutin_uid,
        p.groupe_ref,
        case
            when o.libelle_abrege = 'NI' then null
            when p.type_scrutin = 'motion_censure' and p.n_pour * 2 > n.nb_membres then 'pour'
            when p.type_scrutin = 'motion_censure' then 'pas_pour'
            when p.assez_de_votants then p.position_majoritaire
        end as position_groupe
    from {{ ref('int_an__positions_groupe') }} as p
    inner join {{ ref('int_an__groupes') }} as o using (groupe_ref)
    left join {{ ref('stg_an__scrutins_groupes') }} as n
        on p.scrutin_uid = n.scrutin_uid and p.groupe_ref = n.groupe_ref
)

select
    v.personne_id,
    v.scrutin_uid,
    v.date_scrutin,
    v.type_scrutin,
    o.libelle_abrege as groupe,
    v.position,
    v.par_delegation,
    p.position_groupe,
    coalesce(
        v.position in ('pour', 'contre', 'abstention') and v.position <> p.position_groupe, false
    ) as ecart
from votes as v
left join {{ ref('int_an__groupes') }} as o using (groupe_ref)
left join positions as p on v.scrutin_uid = p.scrutin_uid and v.groupe_ref = p.groupe_ref
