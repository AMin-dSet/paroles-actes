-- No vote is linked to a law whose bill was not tabled yet: two laws can have the same
-- title, such as the amending budgets of August and December 2022.
select s.scrutin_uid, s.numero, s.lien, s.date_scrutin, e.depot
from {{ ref('int_lois__scrutins') }} as s
inner join (
    select numero, min(date_etape) as depot
    from {{ ref('int_lois__etapes') }}
    group by numero
) as e using (numero)
where s.date_scrutin < e.depot
