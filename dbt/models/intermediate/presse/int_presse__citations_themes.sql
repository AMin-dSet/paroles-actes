-- People named in the press articles about each theme, in the comparable text only
-- (title + first characters of the summary). One row per theme, article and person.
-- Being named says nothing of the tone nor of who speaks.
{{ config(materialized='table') }}

select distinct
    a.theme_id,
    a.document_id,
    a.media_id,
    a.jour,
    m.personne_id
from {{ ref('int_presse__articles_themes') }} as a
inner join {{ ref('int_presse__mentions') }} as m
    on a.media_id = m.media_id and a.url = m.url
inner join {{ ref('int_personnes__formes') }} as f
    on m.personne_id = f.personne_id
    and regexp_matches(a.texte_comparable, '\b' || regexp_escape(f.forme) || '\b')
