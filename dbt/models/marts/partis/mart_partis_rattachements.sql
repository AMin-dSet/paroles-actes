-- Party declared by the deputies who sit in each group today. Every year, a deputy says
-- which party they are attached to for its public funding: a group often gathers several.
{{ config(materialized='table') }}

with declares as (
    select
        acteur_ref as personne_id,
        arg_max(organe_libelle, date_debut) as parti_declare,
        max(date_debut) as date_declaration
    from {{ ref('stg_an__mandats') }}
    where type_organe = 'PARPOL' and date_fin is null
    group by acteur_ref
),

actuels as (
    select distinct parti_id, personne_id
    from {{ ref('int_partis__membres') }}
    where date_fin = date '9999-12-31'
)

select
    a.parti_id,
    case
        when d.parti_declare is null or d.parti_declare like 'Non déclaré%' then 'non déclaré'
        when d.parti_declare like 'Non rattaché%' then 'sans rattachement'
        else d.parti_declare
    end as parti_declare,
    count(*) as n_deputes,
    max(d.date_declaration) as date_declaration
from actuels as a
left join declares as d using (personne_id)
group by all
