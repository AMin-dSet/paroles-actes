-- One row per public post of a followed Bluesky account (latest snapshot). Only
-- accounts still followed (seed statut_collecte = ok) are kept.
-- date_creation is set by the author's app and can be backdated: posts imported
-- from another network (an X archive, for instance) keep their original date but
-- reach Bluesky much later. importe_probable flags a post indexed more than 7 days
-- after its date: its date is when it was said, not when it was posted on Bluesky.
select
    p.uri,
    p.did,
    p.handle,
    c.personne_id,
    c.type_acteur,
    c.nom,
    'https://bsky.app/profile/' || p.did || '/post/' || split_part(p.uri, '/', -1) as url,
    cast(p.date_creation as timestamptz) as date_creation,
    cast(cast(p.date_creation as timestamptz) at time zone 'Europe/Paris' as date) as jour,
    cast(p.date_indexation as timestamptz) as date_indexation,
    cast(p.date_indexation as timestamptz)
        > cast(p.date_creation as timestamptz) + interval 7 day as importe_probable,
    p.texte,
    p.langues,
    p.reponse_a is not null as est_reponse,
    p.reponse_a,
    p.fil_racine,
    p.cite,
    p.lien_externe,
    p.type_media,
    p.nb_reponses,
    p.nb_republications,
    p.nb_citations,
    p.nb_likes,
    p.date_collecte
from {{ source('bluesky', 'raw_bluesky_posts') }} as p
inner join {{ ref('comptes_bluesky') }} as c
    on p.did = c.did and c.statut_collecte = 'ok'
