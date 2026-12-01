-- Daily Media Cloud counts, keeping the latest collection for each
-- (expression, perimetre, jour): Media Cloud keeps indexing late stories,
-- so a later collection is the better estimate.
with ranked as (
    select
        *,
        row_number() over (
            partition by expression, perimetre, jour
            order by date_collecte desc
        ) as rang
    from {{ source('mediacloud', 'raw_mediacloud_comptages') }}
)

select
    expression,
    requete,
    perimetre,
    cast(jour as date) as jour,
    n_articles,
    n_articles_total,
    date_collecte
from ranked
where rang = 1
