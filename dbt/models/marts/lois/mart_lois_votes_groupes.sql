-- How each group voted in every public vote on a law: votes, size of the group that day,
-- majority position and share of the voters who took it (part alignée, abstentions
-- included, see cohesion_accord_groupes.md). Members outside any group (NI) have no common
-- position to follow.
{{ config(materialized='table') }}

select
    p.scrutin_uid,
    p.groupe_ref,
    g.libelle_abrege as groupe_abrege,
    g.libelle as groupe_nom,
    coalesce(f.ordre, 999) as ordre,
    p.n_pour,
    p.n_contre,
    p.n_abstention,
    p.n_non_votant,
    n.nb_membres,
    if(g.libelle_abrege = 'NI', null, p.position_majoritaire) as position_majoritaire,
    if(p.assez_de_votants and g.libelle_abrege <> 'NI', p.part_alignee, null) as part_alignee
from {{ ref('int_an__positions_groupe') }} as p
left join {{ ref('int_an__groupes') }} as g using (groupe_ref)
left join {{ ref('stg_an__scrutins_groupes') }} as n
    on p.scrutin_uid = n.scrutin_uid and p.groupe_ref = n.groupe_ref
left join {{ ref('familles_politiques') }} as f on f.etiquette = g.libelle_abrege
where p.scrutin_uid in (select scrutin_uid from {{ ref('int_lois__scrutins') }})
