-- Bills and resolutions (mart_elus_textes) of each party: those whose first signatory was
-- in its group on the day they were tabled, and those of others signed by half of its
-- members or more.
--   porte    : a first signatory belongs to the party
--   collectif: signed by at least half of its deputies that day. The others are the
--              initiative of a few members and do not commit the whole group.
{{ config(materialized='table') }}

with effectifs as (
    select t.dossier_uid, m.parti_id, count(distinct m.personne_id) as effectif
    from {{ ref('mart_elus_textes') }} as t
    inner join {{ ref('int_partis__membres') }} as m on t.date_depot between m.date_debut and m.date_fin
    group by t.dossier_uid, m.parti_id
),

signatures as (
    select
        t.dossier_uid,
        m.parti_id,
        min(s.personne_id) filter (where s.role = 'auteur') as auteur_id,
        count(distinct s.personne_id) filter (where s.role = 'auteur') as n_auteurs,
        count(distinct s.personne_id) as n_signataires
    from {{ ref('mart_elus_textes') }} as t
    inner join {{ ref('mart_elus_propositions') }} as s using (dossier_uid)
    inner join {{ ref('int_partis__membres') }} as m
        on s.personne_id = m.personne_id and t.date_depot between m.date_debut and m.date_fin
    group by t.dossier_uid, m.parti_id
)

select
    s.parti_id,
    s.dossier_uid,
    s.auteur_id,
    s.n_auteurs,
    s.n_signataires,
    e.effectif,
    s.auteur_id is not null as porte,
    s.n_signataires * 2 >= e.effectif as collectif
from signatures as s
inner join effectifs as e using (dossier_uid, parti_id)
where s.auteur_id is not null or s.n_signataires * 2 >= e.effectif
