-- int_acteurs__documents restricted to the documents that mention each theme: one row
-- per theme, actor and document. Press articles use the comparable text
-- (int_presse__articles_themes), speeches the whole paragraph.
{{ config(materialized='table') }}

with themes_documents as (
    select theme_id, document_id from {{ ref('int_presse__articles_themes') }}
    union all
    select theme_id, document_id
    from {{ ref('int_documents_themes') }}
    where source = 'an_seance'
)

select t.theme_id, a.type_acteur, a.acteur_id, a.periode, a.document_id, a.jour
from {{ ref('int_acteurs__documents') }} as a
inner join themes_documents as t using (document_id)
