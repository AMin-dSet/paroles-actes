-- Amendments discussed in each sitting (from its table of contents), with the
-- paragraph where the discussion of each one starts.
select
    a.compte_rendu_uid,
    try_cast(a.numero as integer) as numero_amendement,
    a.sous_amendement,
    a.id_syceron,
    i.ordre_absolu_seance as ordre_debut
from {{ source('an_debats', 'raw_an_cr_amendements') }} as a
left join {{ source('an_debats', 'raw_an_cr_interventions') }} as i
    on a.compte_rendu_uid = i.compte_rendu_uid and a.id_syceron = i.id_syceron
