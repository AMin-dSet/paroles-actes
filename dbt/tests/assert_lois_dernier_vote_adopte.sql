-- The last vote of a chamber on a law that was enacted adopted it, without changing it.
select numero, date_etape, chambre, resultat
from {{ ref('int_lois__etapes') }}
where type_etape = 'lecture'
qualify row_number() over (partition by numero order by date_etape desc, ordre desc) = 1
    and regexp_matches(coalesce(resultat, ''), '^(modifi|rejet|adoptée? avec modif)')
