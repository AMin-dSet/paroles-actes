-- Text under discussion for each agenda point of a sitting: the first level-1 title
-- (TITRE_TEXTE_DISCUSSION) carrying that point number. The document number, when
-- given, is in valeur ("(n[[o]] 3534)").
select
    compte_rendu_uid,
    valeur_ptsodj,
    titre,
    try_cast(regexp_extract(valeur, '(\d+)', 1) as integer) as num_texte
from {{ source('an_debats', 'raw_an_cr_points') }}
where nivpoint = '1' and titre is not null
qualify row_number() over (
    partition by compte_rendu_uid, valeur_ptsodj order by ordre_absolu_seance
) = 1
