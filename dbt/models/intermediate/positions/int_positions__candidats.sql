-- Documents of every source that match a proposition's pattern (seed positions_motifs:
-- the pattern, and its context when there is one, both in the same document): the
-- queue of statements to read and code (by a person, or by the assistant then
-- reviewed). One row per document and family of propositions; "propositions" lists
-- the propositions whose pattern matched, "deja_code" whether the document is coded.
-- depends_on: {{ ref('positions_motifs') }}
{{ config(materialized='table') }}

{%- set lignes = lire_seed(
    "select p.famille, m.proposition_id, m.motif, nullif(m.contexte, '') from "
    ~ ref('positions_motifs') ~ " as m inner join " ~ ref('positions_propositions')
    ~ " as p on m.proposition_id = p.proposition_id order by all"
) %}

with motifs as (
    select p.famille, m.motif
    from {{ ref('positions_motifs') }} as m
    inner join {{ ref('positions_propositions') }} as p on m.proposition_id = p.proposition_id
),

motifs_famille as (
    select famille, string_agg('(' || motif || ')', '|') as motif_famille
    from (select distinct famille, motif from motifs)
    group by famille
),

-- one row per document and pattern; the patterns are constants (macro lire_seed)
documents_motifs as (
    select
        source, document_id, jour, mois, personne_id, role, groupe_label, texte_norm,
        unnest(list_filter([
            {%- for l in lignes %}
            case when regexp_matches(texte_norm, {{ litteral(l[2]) }})
                {%- if l[3] %} and regexp_matches(texte_norm, {{ litteral(l[3]) }}){% endif %}
                then {'famille': {{ litteral(l[0]) }}, 'proposition_id': {{ litteral(l[1]) }}} end{{ "," if not loop.last }}
            {%- endfor %}
        ], x -> x is not null)) as m
    from {{ ref('int_corpus_documents') }}
),

correspondances as (
    select
        m.famille,
        source,
        document_id,
        jour,
        mois,
        personne_id,
        role,
        groupe_label,
        texte_norm,
        string_agg(distinct m.proposition_id, '|' order by m.proposition_id) as propositions
    from documents_motifs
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
