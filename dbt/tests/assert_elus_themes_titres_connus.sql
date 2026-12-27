-- themes_titres completes the seed themes: same identifiers, each once.
select coalesce(t.theme_id, x.theme_id) as theme_id, count(*) as n
from {{ ref('themes') }} as t
full outer join {{ ref('themes_titres') }} as x on t.theme_id = x.theme_id
group by all
having count(*) > 1 or bool_or(t.theme_id is null)
