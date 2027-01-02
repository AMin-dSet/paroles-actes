-- Every text of a thread carries the page it comes from, and its conditions are dated or
-- sourced too: nothing is written from memory.
select fil_id, titre as ligne, source_url
from {{ ref('fils_etapes') }}
where not coalesce(source_url like 'https://%', false)
    or (source_libelle is null)
    or ((source2_url is null) <> (source2_libelle is null))
union all
select fil_id, sujet, source_url
from {{ ref('fils_changements') }}
where not coalesce(source_url like 'https://%', false)
    or not coalesce(avant_source_url like 'https://%', false)
    or source_libelle is null
    or avant_source_libelle is null
    or ((limite is null) <> (limite_source_url is null))
    or ((limite is null) <> (limite_source_libelle is null))
    or ((acte is null) <> (date_acte is null))
union all
select fil_id, mot, source_url
from {{ ref('fils_mots') }}
where not coalesce(source_url like 'https://%', false)
