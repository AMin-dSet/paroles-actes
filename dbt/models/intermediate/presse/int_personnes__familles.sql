-- Political family of each person (seed familles_politiques), from their latest
-- parliamentary group, or from their party when they have no group (non-inscrits,
-- people outside Parliament). Ministers without a seat nor a known party stay
-- 'non classé': nothing is filled in from memory.
select
    p.personne_id,
    p.nom_complet,
    p.fonction,
    coalesce(f.famille, 'non classé') as famille,
    coalesce(f.ordre, 999) as ordre_famille
from {{ ref('int_personnes') }} as p
left join {{ ref('familles_politiques') }} as f
    on f.etiquette = case
        when p.groupe is not null and p.groupe not in ('NI', 'NIPOL') then p.groupe
        else p.parti
    end
