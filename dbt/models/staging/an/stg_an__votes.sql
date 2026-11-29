-- 1:1 cleaning of raw_an_votes.
select
    scrutin_uid,
    acteur_ref,
    mandat_ref,
    groupe_ref,
    position,
    par_delegation,
    cause_position
from {{ source('an', 'raw_an_votes') }}
