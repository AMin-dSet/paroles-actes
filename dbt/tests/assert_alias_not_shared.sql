-- A surname-only alias must not be the surname or first name of another
-- person of the list: it would attribute that person's mentions wrongly.
select a.personne_id, a.alias, p.personne_id as autre_personne, p.nom_complet
from {{ ref('alias_personnes') }} as a
inner join {{ ref('int_personnes') }} as p
    on p.personne_id <> a.personne_id
    and {{ normaliser_texte('a.alias') }} in (
        {{ normaliser_texte('p.nom') }}, {{ normaliser_texte('p.prenom') }}
    )
