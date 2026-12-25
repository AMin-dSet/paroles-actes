-- Pictures of people, groups and parties. Authors are free text on Commons: the notes that
-- are not a name are removed. Licences are written as the page shows them.
select
    type_cible,
    cible_id,
    fichier,
    legende,
    copie,
    case
        when auteur ilike '%unknown author%' then 'auteur inconnu'
        when auteur ilike '%please credit this with%'
            then regexp_extract(auteur, '(?i)please credit this with\s*:\s*(© \S+ \S+)', 1)
        else regexp_replace(auteur, '\s*\(If you can improve.*$', '')
    end as auteur,
    case licence
        when 'Public domain' then 'domaine public'
        when 'European Parliament' then 'réutilisation autorisée par le Parlement européen'
        when 'Attribution' then 'réutilisation libre avec mention de l''auteur'
        when 'FAL' then 'licence Art libre'
        else licence
    end as licence,
    licence_url,
    page_url
from {{ source('images', 'raw_images') }}
