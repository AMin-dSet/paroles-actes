-- Speech paragraphs of each party in public sitting, by speaker, month and theme. theme_id
-- 'tous': all of them, with or without a theme (the denominator of a share).
{{ config(materialized='table') }}

with passages as (
    select document_id, parti_id, personne_id, cast(date_trunc('month', jour) as date) as mois
    from {{ ref('int_partis__documents') }}
),

themes as (
    select distinct document_id, theme_id
    from {{ ref('int_documents_themes') }}
    where source = 'an_seance'
)

select parti_id, personne_id, mois, 'tous' as theme_id, count(*) as n_passages
from passages
group by all

union all

select p.parti_id, p.personne_id, p.mois, t.theme_id, count(*)
from passages as p
inner join themes as t using (document_id)
group by all
