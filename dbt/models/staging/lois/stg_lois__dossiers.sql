-- Legislative files of the Assemblée; for an enacted law, its number and dates.
select
    dossier_uid,
    legislature,
    titre,
    lower(chemin) as chemin,
    nullif(senat_url, '') as senat_url,
    procedure,
    initiateurs,
    loi_numero,
    trim(regexp_replace(loi_titre, '\s+', ' ', 'g')) as loi_titre,
    try_cast(loi_date as date) as loi_date,
    try_cast(jo_date as date) as jo_date
from {{ source('lois', 'raw_an_dossiers') }}
