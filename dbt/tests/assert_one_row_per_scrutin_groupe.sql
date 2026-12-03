select scrutin_uid, groupe_ref, count(*) as n
from {{ ref('int_an__positions_groupe') }}
group by all
having count(*) > 1
