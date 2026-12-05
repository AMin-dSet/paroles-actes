-- Documents of every source that match a proposition's pattern (seed positions_motifs:
-- the pattern, and its context when there is one, both in the same document): the
-- queue of statements to read and code (by a person, or by the assistant then
-- reviewed). One row per document and family of propositions; "propositions" lists
-- the propositions whose pattern matched, "deja_code" whether the document is coded.
{{ config(materialized='table') }}

with motifs as (
    select p.famille, m.proposition_id, m.motif, nullif(m.contexte, '') as contexte
    from {{ ref('positions_motifs') }} as m
    inner join {{ ref('positions_propositions') }} as p on m.proposition_id = p.proposition_id
),

motifs_famille as (
    select famille, string_agg('(' || motif || ')', '|') as motif_famille
    from (select distinct famille, motif from motifs)
    group by famille
),

correspondances as (
    select
        m.famille,
        d.source,
        d.document_id,
        d.jour,
        d.mois,
        d.personne_id,
        d.role,
        d.groupe_label,
        d.texte_norm,
        string_agg(distinct m.proposition_id, '|' order by m.proposition_id) as propositions
    from {{ ref('int_corpus_documents') }} as d
    inner join motifs as m
        on regexp_matches(d.texte_norm, m.motif)
        and (m.contexte is null or regexp_matches(d.texte_norm, m.contexte))
    group by all
)

select
    c.famille,
    c.source,
    c.document_id,
    c.jour,
    c.mois,
    c.personne_id,
    c.role,
    c.groupe_label,
    c.propositions,
    substring(
        c.texte_norm,
        greatest(1, strpos(c.texte_norm, regexp_extract(c.texte_norm, f.motif_famille)) - 200),
        500
    ) as extrait,
    c.document_id in (select reference from {{ ref('positions_paroles') }}) as deja_code
from correspondances as c
inner join motifs_famille as f on c.famille = f.famille
