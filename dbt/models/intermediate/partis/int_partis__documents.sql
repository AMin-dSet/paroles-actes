-- Speech paragraphs of the members of each party in public sitting, with their speaker: the
-- group is that of the day of the speech. Ministers speak for the Government and belong to
-- no party here (int_acteurs__documents files them apart).
{{ config(materialized='table') }}

select
    f.document_id,
    f.jour,
    p.parti_id,
    i.acteur_id as personne_id
from {{ ref('int_acteurs__documents') }} as f
inner join {{ ref('partis') }} as p on f.acteur_id = p.famille
inner join {{ ref('int_acteurs__documents') }} as i
    on f.document_id = i.document_id and i.type_acteur = 'personne'
inner join {{ ref('int_elus') }} as e on i.acteur_id = e.personne_id
where f.type_acteur = 'famille'
