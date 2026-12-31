-- How each group stood in every public vote of int_elus__scrutins: size that day, votes and
-- position, shared by the pages "Élus" (a deputy and their group) and "Partis".
-- position_groupe: position of the majority of its voters (int_an__positions_groupe); null
-- for members outside any group, for a tie, or when too few voted. A motion of censure only
-- records the votes in favour: 'pour' when more than half of the members of the group voted
-- for it, 'pas_pour' otherwise.
-- partage: more than a quarter of its voters voted otherwise than this majority, or a tie.
{{ config(materialized='table') }}

select
    n.scrutin_uid,
    n.groupe_ref,
    g.libelle_abrege as groupe,
    s.date_scrutin,
    s.type_scrutin,
    n.nb_membres,
    coalesce(p.n_pour, 0) as n_pour,
    coalesce(p.n_contre, 0) as n_contre,
    coalesce(p.n_abstention, 0) as n_abstention,
    coalesce(p.assez_de_votants, false) as assez_de_votants,
    case
        when g.libelle_abrege = 'NI' then null
        when s.type_scrutin = 'motion_censure' and coalesce(p.n_pour, 0) * 2 > n.nb_membres then 'pour'
        when s.type_scrutin = 'motion_censure' then 'pas_pour'
        when p.assez_de_votants then p.position_majoritaire
    end as position_groupe,
    coalesce(
        g.libelle_abrege <> 'NI'
        and s.type_scrutin <> 'motion_censure'
        and p.assez_de_votants
        and (p.position_majoritaire is null or p.part_alignee < 0.75), false
    ) as partage
from {{ ref('stg_an__scrutins_groupes') }} as n
inner join {{ ref('int_elus__scrutins') }} as s using (scrutin_uid)
inner join {{ ref('int_an__groupes') }} as g using (groupe_ref)
left join {{ ref('int_an__positions_groupe') }} as p
    on n.scrutin_uid = p.scrutin_uid and n.groupe_ref = p.groupe_ref
