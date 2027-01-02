-- A thread only points to laws, events and votes present in our sources, and a law is
-- dated like the law itself.
select e.fil_id, e.titre as ligne, 'loi absente ou date différente' as probleme
from {{ ref('fils_etapes') }} as e
left join {{ ref('mart_lois') }} as l on e.loi_numero = l.numero
where e.loi_numero is not null and l.date_loi is distinct from e.date_etape
union all
select e.fil_id, e.titre, 'événement absent'
from {{ ref('fils_etapes') }} as e
where e.evenement_id is not null
    and e.evenement_id not in (select evenement_id from {{ ref('evenements') }})
union all
select e.fil_id, e.titre, 'scrutin absent ou sans objet'
from {{ ref('fils_etapes') }} as e
where e.scrutin_uid is not null
    and (e.scrutin_objet is null
        or e.scrutin_uid not in (select scrutin_uid from {{ ref('stg_an__scrutins') }}))
union all
select c.fil_id, c.sujet, 'loi absente du fil, ou date différente'
from {{ ref('fils_changements') }} as c
left join {{ ref('fils_etapes') }} as e
    on c.fil_id = e.fil_id and c.date_acte = e.date_etape
        and coalesce(c.loi_numero, '') = coalesce(e.loi_numero, '')
where c.acte is not null and e.fil_id is null
