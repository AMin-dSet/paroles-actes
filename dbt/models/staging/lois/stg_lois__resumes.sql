-- Summaries of vie-publique.fr, latest version of each text. A bill keeps its number when
-- it becomes a law: its title then starts with "Loi du 23 décembre 2026 …", which gives
-- the date of the law (null for a bill or an ordinance).
with derniers as (
    select
        *,
        regexp_extract(titre, '^Loi (?:organique |constitutionnelle )?du (\d{1,2})(?:er)? (\S+) (\d{4})\b',
            ['jour', 'mois', 'annee']) as d
    from {{ source('lois', 'raw_lois_resumes') }}
    qualify row_number() over (partition by texte_id order by derniere_vue desc, premiere_vue desc) = 1
)

select
    texte_id,
    titre,
    resume,
    type_texte,
    themes,
    url,
    try_cast(date_maj as date) as date_maj,
    try_cast(
        d.annee || '-' || list_position([
            'janvier', 'fevrier', 'mars', 'avril', 'mai', 'juin', 'juillet', 'aout',
            'septembre', 'octobre', 'novembre', 'decembre'
        ], strip_accents(lower(d.mois))) || '-' || d.jour as date
    ) as date_loi,
    derniere_vue
from derniers
