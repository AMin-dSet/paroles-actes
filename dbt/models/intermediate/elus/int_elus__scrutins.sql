-- Public votes that show where a deputy stands on a whole text or on the Government: votes
-- on a whole text, motions of censure, votes of confidence and on a declaration. Votes on
-- amendments and articles are left out: their title does not say what they change.
-- objet: the title without "l'ensemble de" nor the reading; the same for all the votes on
-- a text.
{{ config(materialized='table') }}

with scrutins as (
    select
        s.scrutin_uid,
        s.numero,
        s.legislature,
        s.date_scrutin,
        s.type_scrutin,
        s.titre,
        s.dossier_libelle,
        s.resultat,
        s.nb_votants,
        s.nb_pour,
        s.nb_contre,
        s.nb_abstentions,
        l.numero as loi_numero,
        l.titre as loi_titre,
        regexp_extract(
            s.titre,
            '(?i)\(((première|deuxième|troisième|nouvelle|seconde) lecture|lecture définitive|texte de la commission[^()]*paritaire)[^()]*\)?[ .]*$', 1
        ) as lecture,
        trim(regexp_replace(
            regexp_replace(
                s.titre,
                '(?i)\s*\(((première|deuxième|troisième|nouvelle|seconde) lecture|lecture définitive|texte de la commission|art[^()]*constitution)[^()]*\)?[ .]*$', ''
            ),
            '(?i)^(l[’''](ensemble|article unique|unique article|article premier) (de la|du|de l[’'']|des) ?|la |le )', ''
        ), ' .') as objet
    from {{ ref('int_an__scrutins_types') }} as s
    left join {{ ref('int_lois__scrutins') }} as x using (scrutin_uid)
    left join {{ ref('int_lois') }} as l on x.numero = l.numero
    where s.type_scrutin in ('ensemble', 'motion_censure', 'confiance', 'declaration')
)

select
    scrutin_uid,
    numero,
    legislature,
    date_scrutin,
    type_scrutin,
    titre,
    upper(left(objet, 1)) || substr(objet, 2) as objet,
    case
        when lecture = '' then null
        when lower(lecture) like 'texte de la commission%' then 'texte de la commission mixte paritaire'
        else lower(lecture)
    end as lecture,
    dossier_libelle,
    resultat,
    nb_votants,
    nb_pour,
    nb_contre,
    nb_abstentions,
    loi_numero,
    loi_titre,
    {{ normaliser_texte('objet') }} as cle_texte
from scrutins
