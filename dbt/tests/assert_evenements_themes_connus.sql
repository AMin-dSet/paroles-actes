-- Every theme cited by an event exists in the themes seed.
select e.evenement_id, t.theme_id
from {{ ref('evenements') }} as e,
    unnest(string_split(e.themes, '|')) as t(theme_id)
where t.theme_id not in (select theme_id from {{ ref('themes') }})
