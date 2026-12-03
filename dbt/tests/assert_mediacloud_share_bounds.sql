-- A weekly share of stories is a proportion, and matches never exceed the total.
select *
from {{ ref('int_mediacloud__comptages_semaine') }}
where part_articles < 0 or part_articles > 1 or n_articles > n_articles_total
