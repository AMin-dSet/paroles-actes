-- Mentions of political figures in collected RSS items (title and publisher
-- summary), by match of a searched form (full name, or validated surname-only
-- alias) on normalised text, with word boundaries. One row per article and
-- person. See docs/methodologie/mentions_personnes.md.
-- Fast substring prefilter first, word-boundary regex only on candidates.
{{ config(materialized='table') }}

with articles as (
    select
        media_id,
        url,
        titre,
        date_publication,
        {{ normaliser_texte("coalesce(titre, '')") }} as titre_norm,
        {{ normaliser_texte("coalesce(resume, '')") }} as resume_norm
    from {{ ref('stg_presse__articles') }}
),

formes as (
    select
        personne_id,
        forme,
        type_forme,
        '\b' || regexp_escape(forme) || '\b' as motif
    from {{ ref('int_personnes__formes') }}
),

candidats as (
    select a.*, f.*
    from articles as a
    inner join formes as f
        on contains(a.titre_norm, f.forme) or contains(a.resume_norm, f.forme)
),

trouves as (
    select
        *,
        regexp_matches(titre_norm, motif) as dans_titre
    from candidats
    where regexp_matches(titre_norm, motif) or regexp_matches(resume_norm, motif)
)

select
    t.media_id,
    t.url,
    any_value(t.date_publication) as date_publication,
    t.personne_id,
    any_value(p.nom_complet) as nom_complet,
    bool_or(t.dans_titre) as dans_titre,
    bool_or(t.type_forme = 'nom_complet') as nom_complet_trouve,
    bool_or(t.type_forme = 'alias') as alias_trouve,
    any_value(t.titre) as titre
from trouves as t
inner join {{ ref('int_personnes') }} as p using (personne_id)
group by t.media_id, t.url, t.personne_id
