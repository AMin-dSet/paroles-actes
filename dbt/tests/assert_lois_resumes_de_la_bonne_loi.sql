-- A summary found through the link of Légifrance must be about that law: when its title
-- gives the date of a law, it is the same one.
select l.numero, l.date_loi, r.titre
from {{ ref('int_lois__resumes') }} as r
inner join {{ ref('int_lois') }} as l using (numero)
inner join {{ ref('stg_lois__resumes') }} as s using (texte_id)
where s.date_loi <> l.date_loi
