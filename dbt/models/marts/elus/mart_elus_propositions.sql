-- Who signed each text of mart_elus_textes: one row per deputy and file. auteur: first
-- signatory (some texts have several); cosignataire: signed it with them. Signatures
-- withdrawn later are left out when the file is read (ingestion/lois/an_dossiers.py).
{{ config(materialized='table') }}

with signatures as (
    select dossier_uid, unnest(auteurs) as personne_id, 'auteur' as role
    from {{ ref('stg_lois__propositions') }}

    union all

    select dossier_uid, unnest(cosignataires), 'cosignataire'
    from {{ ref('stg_lois__propositions') }}
)

select
    s.personne_id,
    s.dossier_uid,
    -- 'auteur' comes first in alphabetical order
    min(s.role) as role
from signatures as s
inner join {{ ref('int_elus') }} as e using (personne_id)
group by s.personne_id, s.dossier_uid
