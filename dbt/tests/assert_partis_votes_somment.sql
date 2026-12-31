-- The votes of the parties and of the members outside any group add up to the vote of each
-- member, and a party never has more voters than members.
with partis as (
    select
        scrutin_uid,
        sum(n_pour + n_contre + n_abstention) as n,
        bool_or(n_pour + n_contre + n_abstention > nb_membres) as trop
    from {{ ref('mart_partis_votes') }}
    group by scrutin_uid
),

votes as (
    select v.scrutin_uid, count(*) as n
    from {{ ref('stg_an__votes') }} as v
    inner join {{ ref('mart_partis_groupes') }} as g using (groupe_ref)
    where v.position in ('pour', 'contre', 'abstention')
    group by v.scrutin_uid
)

select p.scrutin_uid, p.n, v.n as n_votes, p.trop
from partis as p
left join votes as v using (scrutin_uid)
where p.trop or p.n <> coalesce(v.n, 0)
