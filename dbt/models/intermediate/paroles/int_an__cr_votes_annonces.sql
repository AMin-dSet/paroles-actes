-- Public votes on amendments as they appear in the sitting reports: the paragraph
-- "Je mets aux voix l'amendement n° 3607." (SCRUT_PUB_ADT_1_2 / _1_6) and the number
-- of voters read from the next result paragraph ("Voici le résultat du scrutin :
-- Nombre de votants 161 …", SCRUT_PUB_ADT_1_4 / _1_8), used to check the link.
{{ config(materialized='table') }}

with paragraphes as (
    select
        i.compte_rendu_uid,
        s.seance_ref,
        i.ordre_absolu_seance,
        i.code_grammaire,
        i.texte
    from {{ source('an_debats', 'raw_an_cr_interventions') }} as i
    inner join {{ ref('stg_an__cr_seances') }} as s using (compte_rendu_uid)
    where i.code_grammaire in (
        'SCRUT_PUB_ADT_1_2', 'SCRUT_PUB_ADT_1_6', 'SCRUT_PUB_ADT_1_4', 'SCRUT_PUB_ADT_1_8'
    )
),

annonces as (
    select
        compte_rendu_uid,
        seance_ref,
        ordre_absolu_seance as ordre_vote,
        try_cast(regexp_extract(texte, 'n[o°]s?[^0-9]{0,3}(\d+)', 1) as integer)
            as numero_amendement
    from paragraphes
    where code_grammaire in ('SCRUT_PUB_ADT_1_2', 'SCRUT_PUB_ADT_1_6')
),

resultats as (
    select
        compte_rendu_uid,
        ordre_absolu_seance,
        try_cast(regexp_extract(texte, 'votants[^0-9]*(\d+)', 1) as integer) as nb_votants
    from paragraphes
    where code_grammaire in ('SCRUT_PUB_ADT_1_4', 'SCRUT_PUB_ADT_1_8')
)

select
    a.compte_rendu_uid,
    a.seance_ref,
    a.ordre_vote,
    a.numero_amendement,
    r.nb_votants
from annonces as a
left join resultats as r
    on a.compte_rendu_uid = r.compte_rendu_uid and r.ordre_absolu_seance > a.ordre_vote
where a.numero_amendement is not null
qualify row_number() over (
    partition by a.compte_rendu_uid, a.ordre_vote order by r.ordre_absolu_seance
) = 1
