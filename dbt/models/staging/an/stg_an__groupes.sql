-- 1:1 cleaning of raw_an_organes (parliamentary groups only).
select
    organe_ref as groupe_ref,
    libelle,
    libelle_abrege,
    legislature,
    cast(date_debut as date) as date_debut,
    cast(date_fin as date) as date_fin
from {{ source('an', 'raw_an_organes') }}
