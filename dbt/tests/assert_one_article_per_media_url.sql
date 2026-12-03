select media_id, url, count(*) as n
from {{ ref('stg_presse__articles') }}
group by all
having count(*) > 1
