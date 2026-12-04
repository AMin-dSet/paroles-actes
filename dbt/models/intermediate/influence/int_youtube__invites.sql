-- Political figures who appear as guests (or speakers) in YouTube videos, as opposed
-- to being only talked about. Rule-based, on the normalised title and the start of the
-- description, for each mention of int_youtube__mentions (self-mentions excluded).
-- One row per video and person, with the first rule that fired (signal) or null.
-- See docs/methodologie/invites_youtube.md; validated on data/gold/youtube_invites_echantillon.csv.
{{ config(materialized='table') }}

{%- set fonction -%}
(depute|deputee|senateur|senatrice|ministre|president|presidente|eurodepute|eurodeputee|maire|porte[- ]parole|candidat|candidate|secretaire|tete de liste|chef|cheffe|fondateur|fondatrice|conseiller|conseillere|vice[- ]president|ancien|ancienne|elu|elue|membre|responsable|coordinat)
{%- endset %}
{#- end of a name: not followed by a letter or a hyphen ("Vallaud" ≠ "Vallaud-Belkacem") #}
{%- set fin = "'([^\\w-]|$)'" %}

with mentions as (
    select m.chaine_id, m.video_id, m.personne_id, m.date_publication, m.format_court
    from {{ ref('int_youtube__mentions') }} as m
    where not m.mention_de_soi
),

textes as (
    select
        video_id,
        {{ normaliser_texte("coalesce(titre, '')") }} as titre_norm,
        {{ normaliser_texte("left(ltrim(coalesce(description, '')), 300)") }} as debut_description
    from {{ ref('stg_youtube__videos') }}
),

-- every searched form of the person (full name, validated alias), as a regex piece
formes as (
    select personne_id, type_forme, regexp_escape(forme) as f
    from {{ ref('int_personnes__formes') }}
),

regles as (
    select
        m.chaine_id,
        m.video_id,
        m.personne_id,
        m.date_publication,
        m.format_court,
        -- 1. speaker of a quoted sentence, the name in signature position right after the
        --    closing quote: « ... » Name, "..." - Name, « ... » Name, députée LFI.
        --    » always closes; a straight or curly quote closes only when glued to the
        --    previous word (an opening quote "MACRON, ... is not taken). A name that
        --    starts a clause (« ... » : Macron rembarré) is not taken either.
        bool_or(regexp_matches(
            t.titre_norm,
            '(»|[^\s«"“]["”])\s*[-–—:,|]?\s*' || f.f
            || '\s*($|[,|(\[]|\s[-–—]|\b(dans|sur|et|invitee?)\b)'
        )) as r_citation,
        -- 2. name closing the title after a spaced separator: "... - Name", "... | Name (député)"
        --    (not a compound such as "BAYROU-MACRON")
        bool_or(regexp_matches(
            t.titre_norm, '(\s[-–—|]|:)\s*' || f.f || '\s*(\([^)]*\))?\s*[!?.]*\s*$'
        )) as r_fin_titre,
        -- 3. explicit guest wording in the title: "entretien avec Name", "invité : Name",
        --    "... - avec Name", "avec Name" closing the title or opening a list of guests
        bool_or(
            regexp_matches(
                t.titre_norm,
                '\b(entretien|interview|rencontre|journee|debat|echange|discussion|conversation|'
                || 'episode|emission|direct|live)s? avec\s+((le|la|l'')\s*)?(\w+\s+)?' || f.f
                || {{ fin }}
            )
            or regexp_matches(
                t.titre_norm,
                '\b(invitee?s?|recoit|recevons|interview de|entretien d'')\b\s*:?\s*'
                || '((le|la|l'')\s*)?(\w+\s+)?' || f.f || {{ fin }}
            )
            or regexp_matches(t.titre_norm, '[-–—|:(\[]\s*avec\s+' || f.f || {{ fin }})
            or regexp_matches(t.titre_norm, '.\bavec\s+' || f.f || '\s*([&\[(]|\bet\b|$)')
        ) as r_formule_titre,
        -- 4. description opening on the full name (not a surname-only alias) followed by
        --    a role: "Name, député ...", "Name : Député européen ...", "Name (UDR), président ..."
        bool_or(f.type_forme = 'nom_complet' and regexp_matches(
            t.debut_description,
            '^' || f.f || '\s*(\([^)]*\))?\s*[,:–—-]\s*[^.]{0,60}\b{{ fonction }}'
        )) as r_debut_description,
        -- 5. explicit guest wording in the description: "nous recevons Name",
        --    "nous accueillons Name", "Name, ... sera notre invité", "Name ... est l'invité"
        bool_or(
            regexp_matches(
                t.debut_description,
                '\b(invitee?s?|nous recevons|nous accueillons|recoit|accueille|en compagnie de|'
                || 'entretien avec|interview de|entretien d''|face a nous)\b\s*:?\s*'
                || '((le|la|l'')\s*)?(\w+\s+)?' || f.f || {{ fin }}
            )
            or regexp_matches(
                t.debut_description,
                f.f || {{ fin }} || '[^.]{0,120}\b(sera (notre |l'')?invitee?|sera avec nous|'
                || '(est|etait) (notre |l'')?invitee?|est venue? nous)'
            )
        ) as r_formule_description
    from mentions as m
    inner join textes as t using (video_id)
    inner join formes as f using (personne_id)
    group by all
)

select
    chaine_id,
    video_id,
    personne_id,
    date_publication,
    format_court,
    case
        when r_citation then 'citation'
        when r_fin_titre then 'fin_titre'
        when r_formule_titre then 'formule_titre'
        when r_debut_description then 'debut_description'
        when r_formule_description then 'formule_description'
    end as signal,
    (r_citation or r_fin_titre or r_formule_titre or r_debut_description or r_formule_description)
        as invite
from regles
