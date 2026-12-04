select
    discours_id,
    titre,
    url,
    date_prononciation,
    type_document,
    type_emetteur,
    type_media,
    media,
    circonstance,
    thematiques,
    descripteurs,
    date_mise_en_ligne
from {{ source('dila', 'raw_dila_discours') }}
