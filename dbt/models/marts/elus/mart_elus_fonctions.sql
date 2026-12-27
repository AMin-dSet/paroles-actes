-- What each deputy was, and when, since June 2022: seats, groups, posts in the Government.
-- One row per continuous period: the source cuts a period at each change of role inside
-- the same group, or when a government resigns and comes back. date_fin null: still running.
{{ config(materialized='table') }}

with sources as (
    select acteur_ref, type_organe, organe_libelle, organe_libelle_abrege, date_debut, date_fin
    from {{ ref('stg_an__mandats') }}
    where
        (type_organe = 'GP' and legislature in (16, 17))
        or (type_organe = 'MINISTERE' and coalesce(date_fin, date '9999-12-31') >= date '2022-06-19')

    union all

    select personne_id, 'ASSEMBLEE', 'Assemblée nationale', 'AN', date_debut, date_fin
    from {{ ref('int_elus__sieges') }}
),

mandats as (
    select
        m.acteur_ref as personne_id,
        case m.type_organe
            when 'ASSEMBLEE' then 'siege'
            when 'GP' then 'groupe'
            else 'gouvernement'
        end as type_fonction,
        case
            when m.type_organe = 'GP' then m.organe_libelle_abrege
            -- the source writes some spaces as non-breaking ones
            else trim(regexp_replace(replace(m.organe_libelle, chr(160), ' '), '\s+', ' ', 'g'))
        end as intitule,
        trim(regexp_replace(replace(m.organe_libelle, chr(160), ' '), '\s+', ' ', 'g')) as intitule_long,
        greatest(m.date_debut, date '2022-06-19') as date_debut,
        coalesce(m.date_fin, date '9999-12-31') as date_fin
    from sources as m
    inner join {{ ref('int_elus') }} as e on m.acteur_ref = e.personne_id
),

-- a period starts when the previous ones of the same kind ended more than 7 days before
debuts as (
    select
        *,
        coalesce(
            date_diff('day', max(date_fin) over (
                partition by personne_id, type_fonction, intitule
                order by date_debut, date_fin
                rows between unbounded preceding and 1 preceding
            ), date_debut) > 7,
            true
        ) as nouvelle
    from mandats
    where date_fin >= date_debut
),

periodes as (
    select
        *,
        sum(cast(nouvelle as integer)) over (
            partition by personne_id, type_fonction, intitule order by date_debut, date_fin
        ) as rang
    from debuts
)

select
    personne_id,
    type_fonction,
    intitule,
    max(intitule_long) as intitule_long,
    min(date_debut) as date_debut,
    nullif(max(date_fin), date '9999-12-31') as date_fin
from periodes
group by personne_id, type_fonction, intitule, rang
