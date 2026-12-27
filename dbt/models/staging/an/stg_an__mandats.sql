-- 1:1 cleaning of raw_an_mandats, with the organe's type and labels.
select
    m.mandat_ref,
    m.acteur_ref,
    m.type_organe,
    m.organe_ref,
    o.libelle as organe_libelle,
    o.libelle_abrege as organe_libelle_abrege,
    m.legislature,
    cast(m.date_debut as date) as date_debut,
    cast(m.date_fin as date) as date_fin,
    m.qualite,
    -- where a deputy was elected; null for any other mandate
    m.departement,
    m.num_departement,
    cast(m.num_circo as integer) as num_circo
from {{ source('an', 'raw_an_mandats') }} as m
left join {{ source('an', 'raw_an_organes_tous') }} as o using (organe_ref)
