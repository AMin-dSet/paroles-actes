-- Steps of a law thread (fils): the seed gives the dates, the summaries and the sources,
-- the open data of the Assemblée gives the counts of the votes, never typed by hand. The
-- page cuts the thread before and after an event from the order of the steps.
select
    e.fil_id,
    row_number() over (partition by e.fil_id order by e.date_etape, e.titre) as ordre,
    e.date_etape,
    e.nature,
    e.titre,
    e.resume,
    e.loi_numero,
    e.evenement_id,
    e.scrutin_uid,
    e.scrutin_objet,
    s.date_scrutin,
    s.nb_pour,
    s.nb_contre,
    s.nb_abstentions,
    e.source_url,
    e.source_libelle,
    e.source2_url,
    e.source2_libelle
from {{ ref('fils_etapes') }} as e
left join {{ ref('stg_an__scrutins') }} as s using (scrutin_uid)
