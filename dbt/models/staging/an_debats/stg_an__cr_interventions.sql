-- One row per speech paragraph of the sitting reports, with the sitting date, the
-- text under discussion and the speaker's person id (PA… as in AMO20; null for
-- collective interjections "PA0" and outside guests, whose ids are negative).
-- Stage directions (applause, interruptions) are kept apart from the speech.
select
    i.compte_rendu_uid,
    i.ordre_absolu_seance,
    i.id_syceron,
    s.date_seance,
    s.jour_seance,
    i.valeur_ptsodj,
    p.titre as titre_point,
    p.num_texte,
    case when regexp_matches(i.id_acteur, '^PA[1-9][0-9]*$') then i.id_acteur end as personne_id,
    i.id_acteur,
    i.id_mandat,
    i.orateur_nom,
    i.orateur_qualite,
    i.code_grammaire,
    starts_with(i.code_grammaire, 'INTERRUPTION') as interruption,
    i.texte,
    i.didascalies,
    i.amendements,
    coalesce(len(regexp_split_to_array(trim(i.texte), '\s+')), 0) as nb_mots,
    s.provisoire
from {{ source('an_debats', 'raw_an_cr_interventions') }} as i
inner join {{ ref('stg_an__cr_seances') }} as s using (compte_rendu_uid)
left join {{ ref('stg_an__cr_points') }} as p using (compte_rendu_uid, valeur_ptsodj)
where i.texte is not null
