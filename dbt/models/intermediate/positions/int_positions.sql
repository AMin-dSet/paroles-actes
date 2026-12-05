-- Every position of a person on a proposition, from what they said (coded statements)
-- and from how they voted (linked roll calls), in one shape.
{{ config(materialized='table') }}

with toutes as (
    select * from {{ ref('int_positions__paroles') }}
    union all by name
    select * from {{ ref('int_positions__votes') }}
)

select
    t.*,
    pe.nom_complet as personne
from toutes as t
left join {{ ref('int_personnes') }} as pe on t.personne_id = pe.personne_id
