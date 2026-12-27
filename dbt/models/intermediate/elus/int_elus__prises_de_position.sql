-- Sentences of the sittings where a deputy says where they stand on a theme: a word of the
-- theme and an explicit wording in the same sentence ("je suis opposé à", "nous voterons",
-- "nous proposons", "il faut"). The wordings are those of the seed
-- prises_de_position_motifs; the first type that matches, by priority, is kept. In the
-- seed, {adv} stands for the few words allowed between subject and verb ("nous ne",
-- "je m'y", "nous, evidemment,") and {groupe} for a group named as subject.
-- It finds clear statements, not every statement: a position can be put otherwise.
-- One row per sentence and theme. Paragraphs whose number is reused by the source for
-- several speakers are left out, as in int_acteurs__documents.
-- depends_on: {{ ref('themes') }}
-- depends_on: {{ ref('prises_de_position_motifs') }}
{{ config(materialized='table') }}

{%- set themes = lire_seed(
    'select theme_id, motif, exclusion from ' ~ ref('themes') ~ ' order by theme_id'
) %}
{%- set motifs = lire_seed(
    'select type_position, motif, exclusion from ' ~ ref('prises_de_position_motifs')
    ~ ' order by priorite'
) %}
{%- set adv = "( (ne|n'|y|en|le|la|les|l'|vous|leur|lui|me|se|nous|bien|donc|aussi|ainsi|evidemment"
    ~ "|resolument|fermement|naturellement|toutefois|egalement|tous|toujours|encore|vivement"
    ~ "|ici|clairement|totalement|par consequent)){0,3} ?" %}
{%- set groupe = "(notre groupe|mon groupe|le groupe [^,.;:]{3,50}"
    ~ "|les deputes (du|de la|des|d') ?[^,.;:]{3,50}|le rassemblement national"
    ~ "|la france insoumise)" %}

with passages as (
    select
        d.document_id,
        d.acteur_id as personne_id,
        d.jour,
        o.role,
        i.texte
    from {{ ref('int_acteurs__documents') }} as d
    inner join {{ ref('int_corpus_documents') }} as o
        on d.document_id = o.document_id and o.source = 'an_seance'
    inner join {{ ref('stg_an__cr_interventions') }} as i
        on split_part(d.document_id, '#', 1) = i.compte_rendu_uid
        and try_cast(split_part(d.document_id, '#', 2) as integer) = i.ordre_absolu_seance
    inner join {{ ref('int_elus') }} as e on d.acteur_id = e.personne_id
    where d.type_acteur = 'personne'
),

-- cut after a full stop, a question or exclamation mark followed by a capital letter
decoupes as (
    select
        document_id,
        personne_id,
        jour,
        role,
        string_split(
            regexp_replace(
                regexp_replace(texte, '([.!?…»])\s+([A-ZÀÂÉÈÊÎÔÛÇ«])', '\1¤\2', 'g'),
                '\s*\n\s*', '¤', 'g'
            ), '¤'
        ) as morceaux
    from passages
),

phrases as (
    select
        document_id,
        personne_id,
        jour,
        role,
        generate_subscripts(morceaux, 1) as rang,
        unnest(morceaux) as morceau
    from decoupes
),

rognees as (
    select document_id, personne_id, jour, role, rang, trim(morceau) as phrase
    from phrases
),

normalisees as (
    select *, {{ normaliser_texte('phrase') }} as norme
    from rognees
    where length(phrase) between 45 and 450
        -- someone else's words
        and not regexp_matches(phrase, ':\s*[«“"]')
),

typees as (
    select
        *,
        case
            {%- for m in motifs %}
            when regexp_matches(
                norme, {{ litteral(m[1] | replace('{adv}', adv) | replace('{groupe}', groupe)) }}
            )
                {%- if m[2] %} and not regexp_matches(norme, {{ litteral(m[2]) }}){% endif %}
                then {{ litteral(m[0]) }}
            {%- else %}
            when false then null
            {%- endfor %}
        end as type_position
    from normalisees
),

themes_de_la_phrase as (
    select
        document_id,
        personne_id,
        jour,
        role,
        rang,
        phrase,
        type_position,
        list_filter([
            {%- for t in themes %}
            case when regexp_matches(norme, {{ litteral(t[1]) }})
                {%- if t[2] %} and not regexp_matches(norme, {{ litteral(t[2]) }}){% endif %}
                then {{ litteral(t[0]) }} end{{ "," if not loop.last }}
            {%- endfor %}
        ], lambda t: t is not null) as themes
    from typees
    where type_position is not null
)

select
    document_id,
    personne_id,
    jour,
    role,
    rang,
    phrase,
    type_position,
    unnest(themes) as theme_id
from themes_de_la_phrase
where array_length(themes) > 0
