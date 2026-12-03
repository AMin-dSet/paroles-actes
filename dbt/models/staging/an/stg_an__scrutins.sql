-- 1:1 cleaning of raw_an_scrutins: types and names only, no business logic.
select
    scrutin_uid,
    numero,
    cast(date_scrutin as date) as date_scrutin,
    legislature,
    titre,
    -- lower case, typographic apostrophes, leading "sur " found in a few titles
    regexp_replace(lower(replace(titre, '’', '''')), '^sur ', '') as titre_normalise,
    type_vote as code_type_vote,
    sort as resultat,
    nb_votants,
    nb_pour,
    nb_contre,
    nb_abstentions
from {{ source('an', 'raw_an_scrutins') }}
