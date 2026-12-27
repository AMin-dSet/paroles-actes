-- Deputies of the 16th and 17th legislatures, one row each: latest seat, group and
-- standing committee. en_fonction: still sitting. Someone may have sat several times
-- (minister then back, by-election): premier_jour and dernier_jour are the ends of all.
with sieges as (
    select
        personne_id as acteur_ref,
        min(date_debut) as premier_jour,
        max(coalesce(date_fin, date '9999-12-31')) as dernier_jour,
        max(legislature) as legislature,
        arg_max(departement, date_debut) as departement,
        arg_max(num_departement, date_debut) as num_departement,
        arg_max(num_circo, date_debut) as num_circo
    from {{ ref('int_elus__sieges') }}
    group by personne_id
),

groupes as (
    select
        m.acteur_ref,
        arg_max(m.organe_libelle_abrege, m.date_debut) as groupe,
        arg_max(m.organe_libelle, m.date_debut) as groupe_nom,
        arg_max(m.qualite, m.date_debut) as groupe_qualite
    from {{ ref('stg_an__mandats') }} as m
    where m.type_organe = 'GP' and m.legislature in (16, 17)
    group by m.acteur_ref
),

commissions as (
    select acteur_ref, arg_max(organe_libelle, date_debut) as commission
    from {{ ref('stg_an__mandats') }}
    where type_organe = 'COMPER' and date_fin is null
    group by acteur_ref
)

select
    s.acteur_ref as personne_id,
    a.civilite,
    a.prenom,
    a.nom,
    a.prenom || ' ' || a.nom as nom_complet,
    s.legislature,
    s.premier_jour,
    nullif(s.dernier_jour, date '9999-12-31') as dernier_jour,
    s.dernier_jour = date '9999-12-31' as en_fonction,
    s.departement,
    s.num_departement,
    s.num_circo,
    g.groupe,
    g.groupe_nom,
    g.groupe_qualite,
    f.famille,
    f.ordre as ordre_groupe,
    c.commission
from sieges as s
inner join {{ ref('stg_an__acteurs') }} as a using (acteur_ref)
left join groupes as g using (acteur_ref)
left join commissions as c using (acteur_ref)
left join {{ ref('familles_politiques') }} as f on g.groupe = f.etiquette
