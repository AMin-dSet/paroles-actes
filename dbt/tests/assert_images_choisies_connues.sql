-- Every picture chosen by hand is for a person, a group or a party that the site shows
-- under that very name, and was found with a free licence. No file: the person must have no
-- picture at all.
with cibles as (
    select 'personne' as type_cible, personne_id as cible_id from {{ ref('int_personnes__familles') }}
    union
    select 'parti', famille from {{ ref('int_personnes__familles') }}
    union
    select 'groupe', groupe_abrege from {{ ref('mart_lois_votes_groupes') }}
)

select c.type_cible, c.cible_id, c.fichier
from {{ ref('images_choisies') }} as c
where (c.type_cible, c.cible_id) not in (select (type_cible, cible_id) from cibles)
    or (c.fichier is null)
    = ((c.type_cible, c.cible_id) in (select (type_cible, cible_id) from {{ ref('stg_images') }}))
