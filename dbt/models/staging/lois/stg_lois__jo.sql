-- Laws read in the Journal officiel of the last days (old laws amended since are in the
-- same archives: int_lois keeps the period studied).
select
    jo_id,
    numero,
    titre,
    try_cast(date_loi as date) as date_loi,
    try_cast(date_publication as date) as date_publication,
    url,
    textes_an,
    cast(lectures as json) as lectures
from {{ source('lois', 'raw_lois_jo') }}
where numero is not null
qualify row_number() over (partition by numero order by date_publication, jo_id) = 1
