-- Groups through which each party has sat at the Assemblée since June 2022, in order.
{{ config(materialized='table') }}

select
    p.parti_id,
    g.groupe_ref,
    g.libelle_abrege as groupe,
    g.libelle as groupe_nom,
    g.date_debut,
    g.date_fin
from {{ ref('int_an__groupes') }} as g
inner join {{ ref('familles_politiques') }} as f on g.libelle_abrege = f.etiquette
inner join {{ ref('partis') }} as p on f.famille = p.famille
