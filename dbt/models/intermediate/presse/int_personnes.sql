-- Political figures searched in media texts: people of AMO20 (deputies,
-- senators, government members of the legislature, current and former) plus a
-- provisional manual list of national figures outside Parliament.
-- Current role from mandates without end date; group and party: the current
-- (or latest) one.
with mandats_courants as (
    select
        acteur_ref,
        bool_or(type_organe = 'ASSEMBLEE' and date_fin is null) as depute,
        bool_or(type_organe = 'SENAT' and date_fin is null) as senateur,
        bool_or(type_organe = 'GOUVERNEMENT' and date_fin is null) as gouvernement,
        arg_max(organe_libelle_abrege, date_debut) filter (
            where type_organe in ('GP', 'GROUPESENAT')
        ) as groupe,
        arg_max(organe_libelle, date_debut) filter (where type_organe = 'PARPOL') as parti
    from {{ ref('stg_an__mandats') }}
    group by acteur_ref
),

an as (
    select
        a.acteur_ref as personne_id,
        a.prenom,
        a.nom,
        concat_ws(', ',
            case when m.gouvernement then 'membre du gouvernement' end,
            case when m.depute then 'député·e' end,
            case when m.senateur then 'sénateur·rice' end
        ) as fonction,
        m.groupe,
        m.parti,
        'an_amo20' as origine
    from {{ ref('stg_an__acteurs') }} as a
    left join mandats_courants as m using (acteur_ref)
),

hors_parlement as (
    select
        personne_id,
        prenom,
        nom,
        fonction,
        null as groupe,
        parti,
        'liste_manuelle' as origine
    from {{ ref('personnalites_hors_parlement') }}
)

select
    *,
    prenom || ' ' || nom as nom_complet,
    {{ normaliser_texte("prenom || ' ' || nom") }} as nom_recherche
from (
    select * from an
    union all
    select * from hors_parlement
)
