-- Mentions of political figures in YouTube video titles and descriptions, same
-- rules as int_presse__mentions (full name or validated alias, normalised text,
-- word boundaries). One row per video and person. mention_de_soi: the channel
-- belongs to the person cited (a politician's own channel).
{{ config(materialized='table') }}

with videos as (
    select
        chaine_id,
        video_id,
        titre,
        date_publication,
        format_court,
        {{ normaliser_texte("coalesce(titre, '')") }} as titre_norm,
        {{ normaliser_texte("coalesce(description, '')") }} as description_norm
    from {{ ref('stg_youtube__videos') }}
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
    select v.*, f.*
    from videos as v
    inner join formes as f
        on contains(v.titre_norm, f.forme) or contains(v.description_norm, f.forme)
),

trouves as (
    select
        *,
        regexp_matches(titre_norm, motif) as dans_titre
    from candidats
    where regexp_matches(titre_norm, motif) or regexp_matches(description_norm, motif)
)

select
    t.chaine_id,
    t.video_id,
    any_value(t.date_publication) as date_publication,
    any_value(t.format_court) as format_court,
    t.personne_id,
    any_value(p.nom_complet) as nom_complet,
    bool_or(t.dans_titre) as dans_titre,
    bool_or(t.type_forme = 'nom_complet') as nom_complet_trouve,
    bool_or(t.type_forme = 'alias') as alias_trouve,
    any_value(t.titre) as titre,
    coalesce(any_value(c.personne_id) = t.personne_id, false) as mention_de_soi
from trouves as t
inner join {{ ref('int_personnes') }} as p using (personne_id)
left join {{ ref('chaines_youtube') }} as c on t.chaine_id = c.chaine_id
group by t.chaine_id, t.video_id, t.personne_id
