-- The votes of the groups add up to the totals of the vote on the whole text of each law
-- (a few corrections of votes after the fact are in one count only: up to 2 tolerated),
-- and no group has more voters than members. The source gives no detail for the votes of
-- the Congress.
with sommes as (
    select
        scrutin_uid,
        sum(n_pour) as n_pour,
        sum(n_contre) as n_contre,
        max((n_pour + n_contre + n_abstention > nb_membres)::int) as groupe_trop_grand
    from {{ ref('mart_lois_votes_groupes') }}
    group by scrutin_uid
)

select l.numero, s.scrutin_uid, s.nb_pour, x.n_pour, s.nb_contre, x.n_contre, x.groupe_trop_grand
from {{ ref('mart_lois') }} as l
inner join {{ ref('mart_lois_scrutins') }} as s on l.scrutin_final = s.scrutin_uid
left join sommes as x using (scrutin_uid)
where l.chambre_decision <> 'Congrès du Parlement'
    and (
        x.scrutin_uid is null
        or abs(s.nb_pour - x.n_pour) > 2
        or abs(s.nb_contre - x.n_contre) > 2
        or x.groupe_trop_grand = 1
    )
