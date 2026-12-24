-- Laws keep coming: none missing for more than 6 months would mean a source has stopped.
select max(date_publication) as derniere
from {{ ref('mart_lois') }}
having max(date_publication) < current_date - 183
