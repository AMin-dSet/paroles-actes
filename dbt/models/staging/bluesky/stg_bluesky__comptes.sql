-- One row per followed account: the seed's identity (person, type) with the profile
-- read at the latest collection (handle and display name may change; the DID stays).
with derniere as (
    select *
    from {{ source('bluesky', 'raw_bluesky_collectes') }}
    qualify row_number() over (partition by did order by date_collecte desc) = 1
)

select
    c.did,
    coalesce(d.handle, c.handle) as handle,
    coalesce(d.nom, c.nom) as nom,
    c.type_acteur,
    c.personne_id,
    c.wikidata,
    c.mandats,
    coalesce(d.verification, '') = 'valid' as verifie_bluesky,
    c.verification as verification_seed,
    c.statut_collecte,
    d.abonnes,
    d.nb_posts_profil,
    d.nb_posts as nb_posts_collectes,
    cast(d.compte_cree_le as timestamptz) as compte_cree_le,
    d.date_collecte as derniere_collecte,
    d.erreur as derniere_erreur
from {{ ref('comptes_bluesky') }} as c
left join derniere as d on c.did = d.did
