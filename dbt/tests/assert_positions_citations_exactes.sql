-- Every coded statement points to an AN speech paragraph of the stated speaker and
-- day, and its quote appears there word for word (non-breaking spaces normalised).
select p.position_id, p.reference
from {{ ref('positions_paroles') }} as p
left join {{ ref('stg_an__cr_interventions') }} as i
    on p.reference = i.compte_rendu_uid || '#' || i.ordre_absolu_seance
where p.reference_type = 'an_intervention'
    and (
        i.texte is null
        or cast(i.date_seance as date) <> p.date
        or regexp_replace(i.orateur_nom, '^(M\.|Mme) ', '') <> p.orateur
        or strpos(replace(replace(i.texte, chr(160), ' '), chr(8239), ' '), p.citation) = 0
    )
