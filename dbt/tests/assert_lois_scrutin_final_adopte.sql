-- The last public vote of the Assemblée on a law that was enacted adopted it.
select l.numero, l.titre, s.scrutin_uid, s.resultat, s.nb_pour, s.nb_contre
from {{ ref('mart_lois') }} as l
inner join {{ ref('mart_lois_scrutins') }} as s on l.scrutin_final = s.scrutin_uid
where s.resultat <> 'adopté'
