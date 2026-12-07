-- Every theme of a proposition exists in the themes seed (to place it on the fresco).
select p.proposition_id, t.theme_id
from {{ ref('positions_propositions') }} as p,
    unnest(string_split(p.themes, '|')) as t(theme_id)
where t.theme_id not in (select theme_id from {{ ref('themes') }})
