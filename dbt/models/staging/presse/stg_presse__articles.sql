-- One row per article (media, url), deduplicated across collection runs.
-- Keeps the first collected version of title and summary, and when the
-- article was first and last seen in the feed.
with ranked as (
    select
        *,
        row_number() over (partition by media_id, url order by date_collecte) as rang,
        min(date_collecte) over (partition by media_id, url) as premiere_collecte,
        max(date_collecte) over (partition by media_id, url) as derniere_collecte,
        count(*) over (partition by media_id, url) as n_collectes
    from {{ source('presse', 'raw_presse_rss_articles') }}
    where url is not null
)

select
    media_id,
    url,
    titre,
    resume,
    auteur,
    categories,
    date_publication,
    premiere_collecte,
    derniere_collecte,
    n_collectes,
    flux_rss
from ranked
where rang = 1
