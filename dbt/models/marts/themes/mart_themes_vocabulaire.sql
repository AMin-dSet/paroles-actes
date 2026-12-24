-- Words and expressions that set an actor apart from the others of its type when they
-- talk about the SAME theme over the same period (outlet vs other outlets, family vs
-- other families, person vs other speakers). Terms: int_documents_termes; each document
-- counts a term once.
-- Kept: terms found in at least 3 documents of the actor, on at least two different days
-- (not the words of a single speech or news item), and for a family from at least two
-- members. A family's own name (seed familles_autodesignation: "au nom du groupe…") is
-- not a distinctive word.
-- Score: log-odds ratio with a prior centred on the term's overall frequency, divided by
-- its standard error (Monroe, Colaresi & Quinn 2008). A high score says "used more often
-- than elsewhere", not "used a lot", nor for or against.
{{ config(materialized='table') }}

{%- set a0 = 20 %}

with tailles as materialized (
    select theme_id, type_acteur, periode, acteur_id, count(*) as n_theme
    from {{ ref('int_acteurs__documents_themes') }}
    group by all
),

tailles_totales as materialized (
    select theme_id, type_acteur, periode, sum(n_theme) as n_theme_tous
    from tailles
    group by all
),

-- one row per theme and document, with the individual (outlet or person) and the family
documents as materialized (
    select
        theme_id,
        document_id,
        any_value(periode) as periode,
        any_value(jour) as jour,
        max(acteur_id) filter (where type_acteur in ('media', 'personne')) as individu,
        max(acteur_id) filter (where type_acteur = 'famille') as famille
    from {{ ref('int_acteurs__documents_themes') }}
    group by theme_id, document_id
),

-- actors with enough documents on the theme: an article weighs more than a paragraph
eligibles as materialized (
    select *
    from tailles
    where n_theme >= case
        when type_acteur = 'media' then {{ var('min_articles_vocabulaire', 10) }}
        else {{ var('min_passages_vocabulaire', 30) }}
    end
),

totaux_termes as materialized (
    select
        d.theme_id, d.periode, t.terme_num,
        count(d.individu) as n_docs_individus,
        count(d.famille) as n_docs_familles
    from documents as d
    inner join {{ ref('int_documents_termes') }} as t using (document_id)
    group by all
),

occurrences as materialized (
{%- for colonne, types in [('individu', "'media', 'personne'"), ('famille', "'famille'")] %}
    select
        d.theme_id, e.type_acteur, d.periode, e.acteur_id, t.terme_num,
        any_value(e.n_theme) as n_theme,
        count(*) as n_docs
    from documents as d
    inner join eligibles as e
        on d.theme_id = e.theme_id and d.periode = e.periode and d.{{ colonne }} = e.acteur_id
        and e.type_acteur in ({{ types }})
    inner join {{ ref('int_documents_termes') }} as t using (document_id)
    group by d.theme_id, e.type_acteur, d.periode, e.acteur_id, t.terme_num
    having count(*) >= {{ var('min_documents_terme', 3) }}
        and min(d.jour) < max(d.jour)
        {%- if colonne == 'famille' %}
        and min(d.individu) < max(d.individu)
        {%- endif %}
    {% if not loop.last %}union all{% endif %}
{%- endfor %}
),

comparaison as (
    select
        o.*,
        case when o.type_acteur = 'famille' then tt.n_docs_familles else tt.n_docs_individus end
            as n_docs_tous,
        n_docs_tous - o.n_docs as n_docs_autres,
        st.n_theme_tous - o.n_theme as n_theme_autres,
        {{ a0 }} * n_docs_tous / st.n_theme_tous as a_terme
    from occurrences as o
    inner join tailles_totales as st using (theme_id, type_acteur, periode)
    inner join totaux_termes as tt using (theme_id, periode, terme_num)
),

scores as (
    select
        *,
        (
            ln((n_docs + a_terme) / (n_theme + {{ a0 }} - n_docs - a_terme))
            - ln((n_docs_autres + a_terme) / (n_theme_autres + {{ a0 }} - n_docs_autres - a_terme))
        ) / sqrt(1 / (n_docs + a_terme) + 1 / (n_docs_autres + a_terme)) as score_z
    from comparaison
),

libelles as (
    select terme_num, any_value(terme) as terme from {{ ref('int_documents_termes') }} group by terme_num
)

select
    s.theme_id,
    s.type_acteur,
    s.periode,
    s.acteur_id,
    v.terme,
    s.n_docs,
    s.n_theme,
    s.n_docs_autres,
    s.n_theme_autres,
    round(s.score_z, 2) as score_z,
    row_number() over (
        partition by s.theme_id, s.type_acteur, s.periode, s.acteur_id
        order by s.score_z desc, v.terme
    ) as rang
from scores as s
inner join libelles as v using (terme_num)
left join {{ ref('int_personnes__familles') }} as pf
    on s.type_acteur = 'personne' and s.acteur_id = pf.personne_id
left join {{ ref('medias') }} as m on s.type_acteur = 'media' and s.acteur_id = m.media_id
left join {{ ref('familles_autodesignation') }} as fa
    on fa.famille = case when s.type_acteur = 'famille' then s.acteur_id else pf.famille end
where s.score_z >= {{ var('min_score_vocabulaire', 2.58) }}
    and (fa.motif is null or not regexp_matches(v.terme, fa.motif))
    and (m.nom is null or not contains(lower(m.nom), v.terme))
qualify rang <= 40
