-- Agreement between pairs of groups: share of common roll calls where both
-- majority positions are identical, per roll-call type and for all types
-- ('tous'), with a 95 % Wilson confidence interval. One row per unordered
-- pair (groupe_a_ref < groupe_b_ref). EXPERIMENTAL (see indicator sheet).
with positions as (
    select p.scrutin_uid, p.type_scrutin, p.groupe_ref, p.position_majoritaire, g.groupe_label
    from {{ ref('int_an__positions_groupe') }} as p
    inner join {{ ref('int_an__groupes') }} as g using (groupe_ref)
    where p.assez_de_votants and p.position_majoritaire is not null
        -- Censure motions only record 'pour' votes (not voting = against):
        -- cohesion and agreement are meaningless there, see indicator sheet.
        and p.type_scrutin <> 'motion_censure'
        -- one legislature at a time: groups of different legislatures never vote together
        and p.legislature = {{ var('legislature_votes', 17) }}
),

pairs as (
    select
        coalesce(a.type_scrutin, 'tous') as type_scrutin,
        a.groupe_ref as groupe_a_ref,
        a.groupe_label as groupe_a_label,
        b.groupe_ref as groupe_b_ref,
        b.groupe_label as groupe_b_label,
        count(*) as n_communs,
        count(*) filter (where a.position_majoritaire = b.position_majoritaire) as n_accords
    from positions as a
    inner join positions as b
        on a.scrutin_uid = b.scrutin_uid and a.groupe_ref < b.groupe_ref
    group by grouping sets (
        (a.type_scrutin, a.groupe_ref, a.groupe_label, b.groupe_ref, b.groupe_label),
        (a.groupe_ref, a.groupe_label, b.groupe_ref, b.groupe_label)
    )
),

wilson as (
    select
        *,
        n_accords::double / n_communs as p,
        1.96 as z
    from pairs
)

select
    type_scrutin,
    groupe_a_ref,
    groupe_a_label,
    groupe_b_ref,
    groupe_b_label,
    n_communs,
    n_accords,
    round(p, 4) as taux_accord,
    round(
        (p + z * z / (2 * n_communs)
         - z * sqrt(p * (1 - p) / n_communs + z * z / (4 * n_communs * n_communs)))
        / (1 + z * z / n_communs), 4
    ) as taux_accord_ic95_bas,
    round(
        (p + z * z / (2 * n_communs)
         + z * sqrt(p * (1 - p) / n_communs + z * z / (4 * n_communs * n_communs)))
        / (1 + z * z / n_communs), 4
    ) as taux_accord_ic95_haut,
    n_communs >= {{ var('min_scrutins_communs') }} as donnees_suffisantes
from wilson
