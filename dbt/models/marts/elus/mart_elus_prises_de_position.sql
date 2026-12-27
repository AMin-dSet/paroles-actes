-- Sentences where a deputy says where they stand on a theme (see
-- int_elus__prises_de_position), with the kind of wording.
{{ config(materialized='table') }}

select
    p.personne_id,
    p.document_id,
    p.rang,
    p.jour,
    p.role = 'gouvernement' as au_gouvernement,
    p.theme_id,
    p.type_position,
    m.libelle as type_libelle,
    m.priorite,
    p.phrase
from {{ ref('int_elus__prises_de_position') }} as p
inner join {{ ref('prises_de_position_motifs') }} as m using (type_position)
