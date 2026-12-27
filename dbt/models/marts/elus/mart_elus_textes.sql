-- Bills and resolutions tabled by deputies, one row per legislative file: title, date,
-- number of signatories and how far it went. A file can hold several versions of a text:
-- the title is that of the last one, the date that of the first.
{{ config(materialized='table') }}

with textes as (
    select
        dossier_uid,
        max(legislature) as legislature,
        arg_max(type_proposition, texte_uid) as type_proposition,
        arg_max(titre, texte_uid) as titre,
        min(date_depot) as date_depot
    from {{ ref('stg_lois__propositions') }}
    group by dossier_uid
),

signataires as (
    select dossier_uid, count(distinct personne_id) as n_signataires
    from (
        select dossier_uid, unnest(list_concat(auteurs, cosignataires)) as personne_id
        from {{ ref('stg_lois__propositions') }}
    )
    group by dossier_uid
),

etapes as (
    select
        dossier_uid,
        arg_max(statut, ordre) filter (
            where statut is not null
                and (regexp_matches(code_acte, '^AN\w*-DEBATS-DEC') or code_acte like 'CMP-DEBATS-AN-DEC%')
        ) as decision,
        coalesce(bool_or(code_acte like '%-RTRINI'), false) as retiree,
        coalesce(bool_or(regexp_matches(code_acte, '^AN\w*-DEBATS')), false) as en_seance,
        coalesce(
            bool_or(regexp_matches(code_acte, '^AN\w*-COM.*-(REUNION|RAPPORT|NOMIN)')), false
        ) as en_commission
    from {{ ref('stg_lois__actes') }}
    group by dossier_uid
)

select
    t.dossier_uid,
    t.legislature,
    t.type_proposition,
    t.titre,
    t.date_depot,
    s.n_signataires,
    case
        when d.loi_numero is not null then 'loi'
        when e.decision like 'rejet%' then 'rejetee'
        when e.decision is not null then 'adoptee'
        when e.retiree then 'retiree'
        when e.en_seance then 'seance'
        when e.en_commission then 'commission'
        else 'deposee'
    end as statut,
    d.loi_numero,
    'https://www.assemblee-nationale.fr/dyn/' || t.legislature || '/dossiers/' || coalesce(d.chemin, t.dossier_uid) as url
from textes as t
left join signataires as s using (dossier_uid)
left join {{ ref('stg_lois__dossiers') }} as d using (dossier_uid)
left join etapes as e using (dossier_uid)
