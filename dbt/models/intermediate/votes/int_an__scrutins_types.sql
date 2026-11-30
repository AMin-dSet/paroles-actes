-- Roll-call type derived from the title with ordered regex rules
-- (seed an_regles_type_scrutin: the lowest priority that matches wins).
with matches as (
    select
        s.scrutin_uid,
        arg_min(r.type_scrutin, r.priorite) as type_scrutin,
        min(r.priorite) as regle_priorite
    from {{ ref('stg_an__scrutins') }} as s
    inner join {{ ref('an_regles_type_scrutin') }} as r
        on regexp_matches(s.titre_normalise, r.motif)
    group by s.scrutin_uid
)

select
    s.*,
    coalesce(m.type_scrutin, 'autre') as type_scrutin,
    m.regle_priorite
from {{ ref('stg_an__scrutins') }} as s
left join matches as m using (scrutin_uid)
