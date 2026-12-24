-- Members who speak about a theme are among the members active that month, and their
-- share of the average number of members in office stays between 0 and 1.
select mois, theme_id, n_membres_theme, n_membres_actifs, part
from {{ ref('mart_themes_executif_mois') }}
where n_membres_theme > n_membres_actifs or part < 0 or part > 1
