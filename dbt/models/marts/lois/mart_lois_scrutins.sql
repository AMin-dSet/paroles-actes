-- Every public vote of the Assemblée on each law, with the rule that links them.
select
    s.numero as loi_numero,
    s.scrutin_uid,
    s.lien,
    t.numero as scrutin_numero,
    t.legislature,
    t.date_scrutin,
    t.type_scrutin,
    t.titre,
    t.resultat,
    t.nb_votants,
    t.nb_pour,
    t.nb_contre,
    t.nb_abstentions
from {{ ref('int_lois__scrutins') }} as s
inner join {{ ref('int_an__scrutins_types') }} as t using (scrutin_uid)
