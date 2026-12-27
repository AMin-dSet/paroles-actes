-- Speech paragraphs of each deputy in public sitting, by month and theme. theme_id 'tous':
-- all their paragraphs, with or without a theme (the denominator of a share). Those spoken
-- as a member of the Government are counted apart: a minister answers on their own field.
{{ config(materialized='table') }}

with passages as (
    select
        d.document_id,
        d.acteur_id as personne_id,
        date_trunc('month', d.jour) as mois,
        o.role = 'gouvernement' as au_gouvernement
    from {{ ref('int_acteurs__documents') }} as d
    inner join {{ ref('int_elus') }} as e on d.acteur_id = e.personne_id
    inner join {{ ref('int_corpus_documents') }} as o
        on d.document_id = o.document_id and o.source = 'an_seance'
    where d.type_acteur = 'personne'
),

themes as (
    select distinct document_id, theme_id
    from {{ ref('int_documents_themes') }}
    where source = 'an_seance'
)

select personne_id, cast(mois as date) as mois, au_gouvernement, 'tous' as theme_id, count(*) as n_passages
from passages
group by all

union all

select p.personne_id, cast(p.mois as date), p.au_gouvernement, t.theme_id, count(*)
from passages as p
inner join themes as t using (document_id)
group by all
