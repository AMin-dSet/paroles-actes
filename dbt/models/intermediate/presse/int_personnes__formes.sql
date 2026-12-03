-- Searched forms of each person: the full name, plus a surname-only alias
-- for a validated list of well-known figures (seed alias_personnes).
select
    personne_id,
    nom_recherche as forme,
    'nom_complet' as type_forme
from {{ ref('int_personnes') }}

union all

select
    personne_id,
    {{ normaliser_texte('alias') }} as forme,
    'alias' as type_forme
from {{ ref('alias_personnes') }}
