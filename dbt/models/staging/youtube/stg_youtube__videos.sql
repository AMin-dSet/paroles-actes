-- One row per video. Title, description and statistics come from the latest
-- collection (channels may edit titles; counts grow), with the first and last
-- collection dates for traceability.
with ranked as (
    select
        *,
        row_number() over (partition by video_id order by date_collecte desc) as rang,
        min(date_collecte) over (partition by video_id) as premiere_collecte,
        count(*) over (partition by video_id) as n_collectes
    from {{ source('youtube', 'raw_youtube_videos') }}
)

select
    video_id,
    chaine_id,
    'https://www.youtube.com/watch?v=' || video_id as url,
    titre,
    description,
    date_publication,
    duree_s,
    format_court,
    direct,
    tags,
    categorie_youtube,
    coalesce(langue_audio, langue) as langue,
    sujets,
    vues,
    likes,
    nb_commentaires,
    placement_produit,
    date_collecte,
    premiere_collecte,
    n_collectes
from ranked
where rang = 1
