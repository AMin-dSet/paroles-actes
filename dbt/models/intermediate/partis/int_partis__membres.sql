-- Who sat in the group of each party, and when, since June 2022. A party is followed
-- through the successive names of its group (seed familles_politiques: LR then DR, SOC-A
-- then SOC...); it is not the party card of the deputies, see mart_partis_rattachements.
-- Members outside any group belong to no party here. date_fin 9999-12-31: still running.
{{ config(materialized='table') }}

select
    m.acteur_ref as personne_id,
    p.parti_id,
    m.organe_ref as groupe_ref,
    m.organe_libelle_abrege as groupe,
    m.qualite,
    m.date_debut,
    coalesce(m.date_fin, date '9999-12-31') as date_fin
from {{ ref('stg_an__mandats') }} as m
inner join {{ ref('int_elus') }} as e on m.acteur_ref = e.personne_id
inner join {{ ref('familles_politiques') }} as f on m.organe_libelle_abrege = f.etiquette
inner join {{ ref('partis') }} as p on f.famille = p.famille
where m.type_organe = 'GP' and m.legislature in (16, 17)
