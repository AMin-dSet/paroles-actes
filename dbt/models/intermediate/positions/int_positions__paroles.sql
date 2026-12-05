-- Coded statements (seed positions_paroles) on their AN speech paragraph: day, person,
-- role and group on that day. The office held that day ("fonction") is, for a member
-- of the government, their title in the executive's documents (vie-publique.fr) of the
-- previous 120 days; for anyone else, their seat and group in the Assemblée.
with codes as (
    select *
    from {{ ref('positions_paroles') }}
    where reference_type = 'an_intervention'
),

paragraphes as (
    select
        c.*,
        i.jour_seance as jour,
        i.personne_id,
        i.orateur_nom,
        i.orateur_qualite,
        o.role,
        o.groupe_ref,
        o.groupe_label,
        g.libelle_abrege as groupe
    from codes as c
    inner join {{ ref('stg_an__cr_interventions') }} as i
        on c.reference = i.compte_rendu_uid || '#' || i.ordre_absolu_seance
    left join {{ ref('int_an__cr_orateurs') }} as o
        on i.compte_rendu_uid = o.compte_rendu_uid
        and i.ordre_absolu_seance = o.ordre_absolu_seance
    left join {{ ref('int_an__groupes') }} as g on o.groupe_ref = g.groupe_ref
),

titres_gouvernement as (
    select
        p.position_id,
        rtrim(trim(di.qualite), ',') as qualite
    from paragraphes as p
    inner join {{ ref('int_personnes') }} as pe on p.personne_id = pe.personne_id
    inner join {{ ref('stg_dila__intervenants') }} as di on pe.nom_recherche = di.nom_recherche
    inner join {{ ref('stg_dila__discours') }} as d on di.discours_id = d.discours_id
    where
        p.role = 'gouvernement'
        and di.qualite is not null
        and d.date_prononciation <= p.jour
        and d.date_prononciation > p.jour - interval 120 day
    qualify row_number() over (
        partition by p.position_id order by d.date_prononciation desc
    ) = 1
)

select
    p.position_id,
    p.proposition_id,
    'parole' as source,
    p.jour,
    p.personne_id,
    p.role,
    p.groupe_ref,
    p.groupe_label,
    p.groupe,
    case
        when p.role = 'gouvernement' then coalesce(t.qualite, p.orateur_qualite)
        else
            (case when p.orateur_nom like 'Mme %' then 'députée' else 'député' end)
            || coalesce(' ' || p.groupe, '')
            || coalesce(' (' || p.orateur_qualite || ')', '')
    end as fonction,
    p.position,
    p.reference_type,
    p.reference,
    p.citation as extrait,
    p.note,
    p.code_par,
    cast(null as boolean) as par_delegation,
    p.statut
from paragraphes as p
left join titres_gouvernement as t on p.position_id = t.position_id
