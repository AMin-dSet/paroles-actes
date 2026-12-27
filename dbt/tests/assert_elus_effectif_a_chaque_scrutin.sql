-- At every vote, the deputies said to be sitting are at most 577 and nearly all there (a few
-- seats are vacant now and then), and nobody who voted is missing from the list.
with effectifs as (
    select scrutin_uid, count(*) as n
    from {{ ref('mart_elus_votes') }}
    group by scrutin_uid
)

select scrutin_uid, n as valeur, 'effectif' as probleme
from effectifs
where n > 577 or n < 560

union all

select v.scrutin_uid, count(*), 'votes sans siège'
from {{ ref('stg_an__votes') }} as v
inner join {{ ref('int_elus__scrutins') }} as s using (scrutin_uid)
left join {{ ref('mart_elus_votes') }} as m
    on v.scrutin_uid = m.scrutin_uid and v.acteur_ref = m.personne_id
where m.personne_id is null
group by v.scrutin_uid
