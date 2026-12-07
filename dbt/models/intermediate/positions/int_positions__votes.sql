-- Votes as positions: each roll call linked to a proposition (seed positions_scrutins)
-- gives every deputy who voted pour, contre or abstention a position on it. The seed
-- says what a vote means: on a deletion amendment, "pour" is a position against the
-- proposition; on an amendment that only restates a ban, "contre" gives no position
-- (position_si_contre empty). Abstention stays "abstention"; non-voters are left out.
select
    ps.scrutin_uid || ':' || v.acteur_ref as position_id,
    ps.proposition_id,
    'vote' as source,
    s.date_scrutin as jour,
    v.acteur_ref as personne_id,
    'depute' as role,
    v.groupe_ref,
    g.groupe_label,
    g.libelle_abrege as groupe,
    (case when a.civilite = 'Mme' then 'députée' else 'député' end)
    || coalesce(' ' || g.libelle_abrege, '') as fonction,
    case v.position
        when 'pour' then ps.position_si_pour
        when 'contre' then ps.position_si_contre
        when 'abstention' then 'abstention'
    end as position,
    'an_scrutin' as reference_type,
    ps.scrutin_uid as reference,
    ps.objet || ' : vote ' || v.position as extrait,
    cast(null as varchar) as note,
    'regle' as code_par,
    v.par_delegation,
    ps.statut
from {{ ref('positions_scrutins') }} as ps
inner join {{ ref('stg_an__scrutins') }} as s on ps.scrutin_uid = s.scrutin_uid
inner join {{ ref('stg_an__votes') }} as v on ps.scrutin_uid = v.scrutin_uid
left join {{ ref('stg_an__acteurs') }} as a on v.acteur_ref = a.acteur_ref
left join {{ ref('int_an__groupes') }} as g on v.groupe_ref = g.groupe_ref
where
    v.position in ('pour', 'contre', 'abstention')
    and case v.position
        when 'pour' then ps.position_si_pour
        when 'contre' then ps.position_si_contre
        else 'abstention'
    end is not null
