-- Shares lie within their confidence interval, itself within [0, 1], and the time
-- steps of mart_themes_acteurs_temps add up to the period totals.
with temps as (
    select theme_id, type_acteur, acteur_id, periode,
        sum(n_documents_theme) as n_documents_theme, sum(n_documents) as n_documents
    from {{ ref('mart_themes_acteurs_temps') }}
    group by all
)

select a.theme_id, a.type_acteur, a.acteur_id, a.periode
from {{ ref('mart_themes_acteurs') }} as a
left join temps as t using (theme_id, type_acteur, acteur_id, periode)
where not (a.ic95_bas - 1e-9 <= a.part and a.part <= a.ic95_haut + 1e-9)
    or a.ic95_bas < -1e-9 or a.ic95_haut > 1 + 1e-9
    or a.n_documents_theme is distinct from t.n_documents_theme
    or a.n_documents is distinct from t.n_documents
