-- 1:1 cleaning of raw_an_acteurs.
select
    acteur_ref,
    civilite,
    trim(prenom) as prenom,
    trim(nom) as nom,
    cast(date_naissance as date) as date_naissance
from {{ source('an', 'raw_an_acteurs') }}
