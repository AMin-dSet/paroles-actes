-- Weekly Media Cloud counts per expression and perimeter (media or collection).
-- part_articles = share of the perimeter's stories that week matching the
-- expression: compare media on this share, never on raw counts, because
-- Media Cloud's coverage differs widely between media (docs/sources.md).
-- couverture_suffisante flags weeks with at least min_articles_semaine stories
-- and 7 collected days.
with semaine as (
    select
        expression,
        perimetre,
        date_trunc('week', jour)::date as semaine,
        count(*) as n_jours,
        sum(n_articles) as n_articles,
        sum(n_articles_total) as n_articles_total
    from {{ ref('stg_mediacloud__comptages') }}
    group by all
)

select
    s.expression,
    s.perimetre,
    m.nom as media_nom,
    m.statut_collecte,
    s.semaine,
    s.n_jours,
    s.n_articles,
    s.n_articles_total,
    s.n_articles / nullif(s.n_articles_total, 0) as part_articles,
    s.n_jours = 7
    and s.n_articles_total >= {{ var('min_articles_semaine') }} as couverture_suffisante
from semaine as s
left join {{ ref('medias') }} as m on s.perimetre = m.media_id
