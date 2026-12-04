-- Each public vote on an amendment linked to its debate in the sitting report:
--   1. the vote announcement in the same sitting (seance_ref) for the same amendment
--      number; when several match (re-votes), the one with the same number of voters;
--   2. the debate window: from the paragraph where the amendment's discussion starts
--      (table of contents) to the vote announcement.
-- lien: 'votants_concordants' (number of voters equal), 'numero_seul' (same sitting
-- and number, voters differ or unread). debut_trouve is false when the start of the
-- discussion is unknown (no window, no speakers).
{{ config(materialized='table') }}

with candidats as (
    select
        s.scrutin_uid,
        s.numero_amendement,
        s.nb_votants as nb_votants_scrutin,
        a.compte_rendu_uid,
        a.ordre_vote,
        a.nb_votants as nb_votants_cr,
        coalesce(a.nb_votants = s.nb_votants, false) as concordant
    from {{ ref('stg_an__scrutins') }} as s
    inner join {{ ref('int_an__cr_votes_annonces') }} as a
        on s.seance_ref = a.seance_ref and s.numero_amendement = a.numero_amendement
    where s.numero_amendement is not null
),

lies as (
    select *
    from candidats
    qualify row_number() over (
        partition by scrutin_uid order by concordant desc, ordre_vote
    ) = 1
)

select
    l.scrutin_uid,
    l.numero_amendement,
    l.compte_rendu_uid,
    l.ordre_vote,
    case when l.concordant then 'votants_concordants' else 'numero_seul' end as lien,
    max(d.ordre_debut) as ordre_debut,
    max(d.ordre_debut) is not null as debut_trouve
from lies as l
left join {{ ref('stg_an__cr_amendements') }} as d
    on l.compte_rendu_uid = d.compte_rendu_uid
    and l.numero_amendement = d.numero_amendement
    and d.ordre_debut < l.ordre_vote
group by all
