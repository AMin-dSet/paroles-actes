-- Every group of the Assemblée since 2022 belongs to a party of the page "Partis", except
-- the members outside any group. A new group must be added to familles_politiques.
select g.groupe_ref, g.libelle_abrege, g.libelle
from {{ ref('int_an__groupes') }} as g
left join {{ ref('mart_partis_groupes') }} as p using (groupe_ref)
where p.groupe_ref is null and g.libelle_abrege <> 'NI'
