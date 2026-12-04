-- 1:1 cleaning of raw_an_scrutins: types and names only, no business logic.
select
    scrutin_uid,
    numero,
    cast(date_scrutin as date) as date_scrutin,
    legislature,
    -- same id as the sitting reports' seance_ref (stg_an__cr_seances)
    seance_ref,
    dossier_ref,
    dossier_libelle,
    titre,
    -- voted amendment: first number of the title ("l'amendement n° 874 de …",
    -- "le sous-amendement n° 45 … à l'amendement n° 39", "l'amendement n° 955 … et les
    -- amendements identiques suivants"); null when the vote is not on an amendment
    case
        when regexp_matches(lower(titre), '^(l.amendement|le sous-amendm)')
            then try_cast(regexp_extract(titre, 'n°\s?(\d+)', 1) as integer)
    end as numero_amendement,
    regexp_matches(lower(titre), '^le sous-amendm') as sous_amendement,
    -- lower case, typographic apostrophes, leading "sur " found in a few titles
    regexp_replace(lower(replace(titre, '’', '''')), '^sur ', '') as titre_normalise,
    type_vote as code_type_vote,
    sort as resultat,
    nb_votants,
    nb_pour,
    nb_contre,
    nb_abstentions
from {{ source('an', 'raw_an_scrutins') }}
