-- Mentions of political figures in collected RSS items (title and publisher
-- summary), by exact full-name match on normalised text, with word boundaries.
-- High precision, partial recall: a person named by surname only
-- ("Bardella répond...") is not detected. See docs/methodologie/mentions_personnes.md.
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

personnes as (
    select
        personne_id,
        nom_complet,
        nom_recherche,
        '\b' || regexp_escape(nom_recherche) || '\b' as motif
    from {{ ref('int_personnes') }}
),

candidats as (
    select a.*, p.*
    from articles as a
    inner join personnes as p
        on contains(a.titre_norm, p.nom_recherche) or contains(a.resume_norm, p.nom_recherche)
)

select
    media_id,
    url,
    date_publication,
    personne_id,
    nom_complet,
    regexp_matches(titre_norm, motif) as dans_titre,
    titre
from candidats
where regexp_matches(titre_norm, motif) or regexp_matches(resume_norm, motif)
