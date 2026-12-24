-- Number of members of each group on the day of each roll call.
select scrutin_uid, groupe_ref, nb_membres
from {{ source('an', 'raw_an_scrutins_groupes') }}
where groupe_ref <> 'PO0'
