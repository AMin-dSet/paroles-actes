-- Steps of the legislative files, in order. lecture: the reading a step belongs to
-- (AN1, SN1, AN2, CMP, ANNLEC: new reading, ANLDEF: final reading, CC, PROM…).
select
    dossier_uid,
    ordre,
    code_acte,
    split_part(code_acte, '-', 1) as lecture,
    libelle,
    try_cast(date_acte as date) as date_acte,
    organe_ref,
    statut,
    scrutins,
    textes
from {{ source('lois', 'raw_an_dossiers_actes') }}
