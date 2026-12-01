-- One count per expression, perimeter and day after deduplication.
select expression, perimetre, jour, count(*) as n
from {{ ref('stg_mediacloud__comptages') }}
group by all
having count(*) > 1
