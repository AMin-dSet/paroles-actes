select
    compte_rendu_uid,
    seance_ref,
    date_seance,
    cast(date_seance as date) as jour_seance,
    try_cast(num_seance as integer) as num_seance,
    session,
    try_cast(legislature as integer) as legislature,
    etat,
    etat <> 'complet' as provisoire
from {{ source('an_debats', 'raw_an_cr_seances') }}
