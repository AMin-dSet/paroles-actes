-- Group cohesion per roll-call type, plus all types together ('tous').
-- Only (roll call, group) pairs with at least var('min_votants_groupe')
-- expressed votes are counted. EXPERIMENTAL until the indicator sheet
-- docs/methodologie/cohesion_accord_groupes.md is validated.
with base as (
    select p.*, g.groupe_label
    from {{ ref('int_an__positions_groupe') }} as p
    inner join {{ ref('int_an__groupes') }} as g using (groupe_ref)
    where p.assez_de_votants
        -- Censure motions only record 'pour' votes (not voting = against):
        -- cohesion and agreement are meaningless there, see indicator sheet.
        and p.type_scrutin <> 'motion_censure'
        -- one legislature at a time: groups of different legislatures never vote together
        and p.legislature = {{ var('legislature_votes', 17) }}
)

select
    coalesce(type_scrutin, 'tous') as type_scrutin,
    groupe_ref,
    groupe_label,
    count(*) as n_scrutins,
    count(rice) as n_scrutins_rice,
    round(avg(rice), 4) as rice_moyen,
    round(median(rice), 4) as rice_median,
    -- share of roll calls where the group split badly (Rice < 0.5,
    -- i.e. the minority is over a quarter of pour + contre)
    round(avg((rice < 0.5)::int), 4) as part_scrutins_divises,
    round(avg(part_alignee), 4) as part_alignee_moyenne,
    min(date_scrutin) as premier_scrutin,
    max(date_scrutin) as dernier_scrutin
from base
group by grouping sets ((type_scrutin, groupe_ref, groupe_label), (groupe_ref, groupe_label))
