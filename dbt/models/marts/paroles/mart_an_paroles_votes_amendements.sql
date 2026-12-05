-- Who spoke in the debate on an amendment, and how did they vote on it?
-- One row per public vote on an amendment and per person who spoke in its debate
-- window (chairing excluded), with their role, their group on that day, how much they
-- said, and their recorded vote (null = no vote recorded: absent or not taking part).
-- This is a factual link, not a stance: whether a speech supports or opposes the
-- amendment is not read here.
with fenetres as (
    select *
    from {{ ref('int_an__scrutins_debats') }}
    where debut_trouve
),

paroles as (
    select
        f.scrutin_uid,
        o.personne_id,
        any_value(o.role) as role,
        any_value(o.groupe_ref) as groupe_ref_seance,
        any_value(o.groupe_label) as groupe_label_seance,
        count(*) filter (where not o.interruption) as nb_prises_parole,
        count(*) filter (where o.interruption) as nb_interruptions,
        sum(o.nb_mots) filter (where not o.interruption) as nb_mots,
        min(o.ordre_absolu_seance) = min(min(o.ordre_absolu_seance)) over (partition by f.scrutin_uid)
            as premier_orateur
    from fenetres as f
    inner join {{ ref('int_an__cr_orateurs') }} as o
        on f.compte_rendu_uid = o.compte_rendu_uid
        and o.ordre_absolu_seance >= f.ordre_debut
        and o.ordre_absolu_seance < f.ordre_vote
    where o.role <> 'presidence'
    group by f.scrutin_uid, o.personne_id
)

select
    p.scrutin_uid,
    s.date_scrutin,
    s.numero_amendement,
    s.sous_amendement,
    s.dossier_libelle,
    s.titre,
    s.resultat,
    f.lien,
    p.personne_id,
    pe.nom_complet,
    p.role,
    p.groupe_ref_seance,
    p.groupe_label_seance,
    p.premier_orateur,
    p.nb_prises_parole,
    p.nb_interruptions,
    p.nb_mots,
    v.position as vote,
    v.par_delegation
from paroles as p
inner join fenetres as f using (scrutin_uid)
inner join {{ ref('stg_an__scrutins') }} as s using (scrutin_uid)
left join {{ ref('int_personnes') }} as pe using (personne_id)
left join {{ ref('stg_an__votes') }} as v
    on p.scrutin_uid = v.scrutin_uid and p.personne_id = v.acteur_ref
