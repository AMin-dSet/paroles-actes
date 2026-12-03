-- The Wilson interval must contain the observed rate and stay within [0, 1].
select *
from {{ ref('mart_vote_accord_groupes') }}
where not (0 <= taux_accord_ic95_bas
           and taux_accord_ic95_bas <= taux_accord
           and taux_accord <= taux_accord_ic95_haut
           and taux_accord_ic95_haut <= 1)
