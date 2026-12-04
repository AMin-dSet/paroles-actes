-- Latest snapshot of each followed channel.
select * exclude (rang)
from (
    select
        *,
        row_number() over (partition by chaine_id order by date_collecte desc) as rang
    from {{ source('youtube', 'raw_youtube_chaines') }}
)
where rang = 1
