-- Parties of the page "Partis", one row each: those that have a group at the Assemblée.
-- n_deputes: members of the group today; president_id: who chairs it today.
{{ config(materialized='table') }}

select
    p.parti_id,
    p.famille,
    p.nom,
    min(f.ordre) as ordre,
    count(distinct m.personne_id) filter (where m.date_fin = date '9999-12-31') as n_deputes,
    count(distinct m.personne_id) as n_deputes_depuis_2022,
    arg_max(m.personne_id, m.date_debut) filter (
        where m.date_fin = date '9999-12-31' and m.qualite = 'Président'
    ) as president_id
from {{ ref('partis') }} as p
inner join {{ ref('familles_politiques') }} as f on p.famille = f.famille
inner join {{ ref('int_partis__membres') }} as m on p.parti_id = m.parti_id
group by p.parti_id, p.famille, p.nom
