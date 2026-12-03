-- Shares of guest families must sum to 1 within each channel.
select chaine_id, sum(part) as total
from {{ ref('mart_youtube_invites_famille') }}
group by chaine_id
having abs(sum(part) - 1) > 1e-9
