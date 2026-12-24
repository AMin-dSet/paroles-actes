-- The average number of members of the executive stays plausible every month of the
-- corpus: fewer than 20 would mean missing mandates, more than 60 two governments
-- counted at once.
select mois, effectif_moyen
from (select distinct mois, effectif_moyen from {{ ref('mart_themes_executif_mois') }})
where mois >= date '2022-07-01'
    and (effectif_moyen < 20 or effectif_moyen > 60)
