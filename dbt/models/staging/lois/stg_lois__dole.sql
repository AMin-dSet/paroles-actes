-- Enacted laws of the legislative files of Légifrance (DOLE).
select
    dole_id,
    jo_id,
    numero,
    try_cast(date_loi as date) as date_loi,
    titre,
    expose_motifs,
    cast(liens as json) as liens
from {{ source('lois', 'raw_lois_dole') }}
where type = 'LOI_PUBLIEE' and numero is not null
-- a law and its correction can both have a file: keep the richest
qualify row_number() over (partition by numero order by array_length(expose_motifs) desc, dole_id) = 1
