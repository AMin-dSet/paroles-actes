-- Every AN group (both legislatures) belongs to a political family, otherwise its
-- speeches silently disappear from the comparisons between families. Non-inscrits are
-- not a group; "À Droite" (July to September 2024) never spoke in a sitting.
select g.groupe_ref, g.libelle_abrege
from {{ ref('int_an__groupes') }} as g
left join {{ ref('familles_politiques') }} as f on g.libelle_abrege = f.etiquette
where f.famille is null and g.libelle_abrege not in ('NI', 'AD')
