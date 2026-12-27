-- Bills and resolutions tabled by deputies: authors and cosignatories of each text. A file
-- can hold several versions of a text (corrected, or replaced).
select
    texte_uid,
    dossier_uid,
    legislature,
    case
        when type = 'PION' and sous_type = 'CONST' then 'loi_constitutionnelle'
        when type = 'PION' and sous_type = 'ORG' then 'loi_organique'
        when type = 'PION' and sous_type = 'REFART11' then 'loi_referendaire'
        when type = 'PION' then 'loi'
        when sous_type = 'TVXINSTITEUROP' then 'resolution_europeenne'
        when sous_type = 'COMENQ' then 'commission_enquete'
        when sous_type = 'ACCPRESRP' then 'destitution'
        else 'resolution'
    end as type_proposition,
    trim(regexp_replace(titre, '\s+', ' ', 'g')) as titre,
    try_cast(date_depot as date) as date_depot,
    auteurs,
    cosignataires
from {{ source('lois', 'raw_an_propositions') }}
