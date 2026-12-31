-- How each party voted in every public vote of int_elus__scrutins held while it had a group
-- (see int_an__groupes_scrutins for the position and the divided votes).
{{ config(materialized='table') }}

select
    g.parti_id,
    v.scrutin_uid,
    v.groupe,
    v.date_scrutin,
    v.type_scrutin,
    v.nb_membres,
    v.n_pour,
    v.n_contre,
    v.n_abstention,
    v.assez_de_votants,
    v.position_groupe as position,
    v.partage
from {{ ref('int_an__groupes_scrutins') }} as v
inner join {{ ref('mart_partis_groupes') }} as g using (groupe_ref)
