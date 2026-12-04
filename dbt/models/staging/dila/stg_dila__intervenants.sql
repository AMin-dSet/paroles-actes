-- Speakers of each document, without journalists (interviewers), with a normalised
-- name for matching with int_personnes.
select
    discours_id,
    rang,
    nom,
    qualite,
    {{ normaliser_texte('nom') }} as nom_recherche,
    lower(coalesce(qualite, '')) like 'journaliste%' as journaliste
from {{ source('dila', 'raw_dila_intervenants') }}
where nom is not null
