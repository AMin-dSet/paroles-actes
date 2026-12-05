-- Documents of the discours publics collection linked to the people we follow
-- (int_personnes), by exact match of the normalised full name. Journalists excluded.
-- One row per document and person.
select
    d.discours_id,
    d.date_prononciation,
    d.type_document,
    d.media,
    d.titre,
    d.url,
    p.personne_id,
    p.nom_complet,
    i.qualite
from {{ ref('stg_dila__intervenants') }} as i
inner join {{ ref('int_personnes') }} as p on i.nom_recherche = p.nom_recherche
inner join {{ ref('stg_dila__discours') }} as d using (discours_id)
where not i.journaliste
qualify row_number() over (partition by d.discours_id, p.personne_id order by i.rang) = 1
