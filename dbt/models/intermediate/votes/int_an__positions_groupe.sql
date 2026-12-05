-- One row per (roll call, parliamentary group): vote counts, majority position
-- and two cohesion measures.
--   rice          = |pour - contre| / (pour + contre)   (classic Rice index,
--                   abstentions ignored; null when nobody voted pour or contre)
--   part_alignee  = share of the group's expressed votes (pour, contre,
--                   abstention) equal to the majority position
-- PO0 is excluded: it is not a group but the code used when the source does
-- not break the vote down by group (14 roll calls in the 17th legislature).
with counts as (
    select
        scrutin_uid,
        groupe_ref,
        count(*) filter (where position = 'pour') as n_pour,
        count(*) filter (where position = 'contre') as n_contre,
        count(*) filter (where position = 'abstention') as n_abstention,
        count(*) filter (where position = 'non_votant') as n_non_votant
    from {{ ref('stg_an__votes') }}
    where groupe_ref <> 'PO0'
    group by all
),

measures as (
    select
        *,
        n_pour + n_contre + n_abstention as n_exprimes,
        greatest(n_pour, n_contre, n_abstention) as n_max,
        -- number of positions reaching the max: > 1 means a tie
        (n_pour = greatest(n_pour, n_contre, n_abstention))::int
        + (n_contre = greatest(n_pour, n_contre, n_abstention))::int
        + (n_abstention = greatest(n_pour, n_contre, n_abstention))::int as n_ex_aequo
    from counts
)

select
    m.scrutin_uid,
    t.date_scrutin,
    sc.legislature,
    t.type_scrutin,
    m.groupe_ref,
    m.n_pour,
    m.n_contre,
    m.n_abstention,
    m.n_non_votant,
    m.n_exprimes,
    case
        when m.n_exprimes = 0 or m.n_ex_aequo > 1 then null
        when m.n_pour = m.n_max then 'pour'
        when m.n_contre = m.n_max then 'contre'
        else 'abstention'
    end as position_majoritaire,
    case
        when m.n_pour + m.n_contre > 0
            then abs(m.n_pour - m.n_contre)::double / (m.n_pour + m.n_contre)
    end as rice,
    case when m.n_exprimes > 0 then m.n_max::double / m.n_exprimes end as part_alignee,
    m.n_exprimes >= {{ var('min_votants_groupe') }} as assez_de_votants
from measures as m
inner join {{ ref('int_an__scrutins_types') }} as t using (scrutin_uid)
inner join {{ ref('stg_an__scrutins') }} as sc using (scrutin_uid)
