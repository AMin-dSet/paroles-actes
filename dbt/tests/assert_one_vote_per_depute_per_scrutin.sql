-- A deputy appears at most once per roll call.
select scrutin_uid, acteur_ref, count(*) as n
from {{ ref('stg_an__votes') }}
group by all
having count(*) > 1
