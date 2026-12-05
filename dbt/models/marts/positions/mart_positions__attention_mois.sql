-- Attention to a family of propositions, month by month and by source: share of the
-- source's documents of the month that match one of its patterns. Same reading as
-- mart_themes_mois: compare the timing of the peaks, not the levels across sources.
with totaux as (
    select source, mois, count(*) as n_documents
    from {{ ref('int_corpus_documents') }}
    group by all
),

par_famille as (
    select famille, source, mois, count(*) as n_documents_famille
    from {{ ref('int_positions__candidats') }}
    group by all
)

select
    f.famille,
    t.source,
    t.mois,
    coalesce(p.n_documents_famille, 0) as n_documents_famille,
    t.n_documents,
    coalesce(p.n_documents_famille, 0) / t.n_documents as part
from totaux as t
cross join (select distinct famille from {{ ref('positions_propositions') }}) as f
left join par_famille as p
    on f.famille = p.famille and t.source = p.source and t.mois = p.mois
