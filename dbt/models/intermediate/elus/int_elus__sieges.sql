-- Periods during which a deputy of the 16th and 17th legislatures was sitting. For someone
-- who came in during the legislature (substitute of a minister, by-election, minister back
-- to the Assemblée), the source often dates the seat from the general election. The real
-- first day is then the one they joined a group, "non inscrit" included, after their
-- previous seat if they had one. Newly elected deputies join a group within three weeks, so
-- a gap of more than 30 days reveals such a case.
with mandats as (
    select
        mandat_ref,
        acteur_ref,
        legislature,
        date_debut,
        date_fin,
        departement,
        num_departement,
        num_circo,
        -- end of the previous seat of the same legislature
        lag(date_fin) over (
            partition by acteur_ref, legislature
            order by coalesce(date_fin, date '9999-12-31'), mandat_ref
        ) as fin_precedent
    from {{ ref('stg_an__mandats') }}
    where type_organe = 'ASSEMBLEE' and legislature in (16, 17)
),

premiers_groupes as (
    select m.mandat_ref, min(g.date_debut) as premier_groupe
    from mandats as m
    inner join {{ ref('stg_an__mandats') }} as g
        on m.acteur_ref = g.acteur_ref
        and g.type_organe = 'GP'
        and g.date_debut >= m.date_debut
        and g.date_debut > coalesce(m.fin_precedent, date '1900-01-01')
        and g.date_debut <= coalesce(m.date_fin, date '9999-12-31')
    group by m.mandat_ref
)

select
    m.mandat_ref,
    m.acteur_ref as personne_id,
    m.legislature,
    case
        when m.fin_precedent >= m.date_debut
            then coalesce(p.premier_groupe, cast(m.fin_precedent + interval 1 day as date))
        when p.premier_groupe > cast(m.date_debut + interval 30 day as date) then p.premier_groupe
        else m.date_debut
    end as date_debut,
    m.date_fin,
    m.departement,
    m.num_departement,
    m.num_circo
from mandats as m
left join premiers_groupes as p using (mandat_ref)
