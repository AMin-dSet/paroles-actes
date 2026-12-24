-- Themes of each press article, for comparisons BETWEEN outlets: the theme must be
-- found in the comparable text (title + first characters of the summary, see macro
-- texte_presse_comparable), not only somewhere in a summary of any length.
-- Channels named as the place of an interview ("a déclaré X, ce lundi sur CNews") are
-- removed first: CNews and Europe 1 sign most of their summaries that way, which counted
-- 131 of 133 CNews articles in the theme "médias" by mistake.
-- Starts from int_documents_themes (full text) so that few regexes are run.
{{ config(materialized='table') }}

with articles as (
    select
        media_id || '#' || url as document_id,
        media_id,
        url,
        titre,
        cast(coalesce(date_publication, premiere_collecte) as date) as jour,
        coalesce(date_publication, premiere_collecte) as date_article,
        {{ normaliser_texte("coalesce(titre, '')") }} as titre_norm,
        {{ texte_presse_comparable('titre', 'resume') }} as texte_comparable
    from {{ ref('stg_presse__articles') }}
),

sans_signature as (
    select
        *,
        regexp_replace(
            texte_comparable,
            '\b(sur|a|pour) (europe 1 ?(-|et) ?)?(cnews|c8|france televisions|radio france)\b',
            ' ', 'g'
        ) as texte_theme
    from articles
)

select
    t.theme_id,
    a.document_id,
    a.media_id,
    a.url,
    a.titre,
    a.jour,
    a.date_article,
    a.texte_comparable,
    regexp_matches(a.titre_norm, th.motif) as dans_titre
from {{ ref('int_documents_themes') }} as t
inner join sans_signature as a on t.document_id = a.document_id
inner join {{ ref('themes') }} as th
    on t.theme_id = th.theme_id
    and regexp_matches(a.texte_theme, th.motif)
where t.source = 'presse'
