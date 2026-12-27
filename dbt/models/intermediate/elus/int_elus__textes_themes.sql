-- Themes of a text, from its title only: the votes of int_elus__scrutins and the bills and
-- resolutions of deputies. A title is short and names its subject: beside the patterns of
-- the seed themes, made for speeches, those of themes_titres accept words that would be too
-- common in a speech ("sante", "eau"). A text can have several themes, or none: the themes
-- of the site do not cover everything (defence, sport, culture...).
-- depends_on: {{ ref('themes') }}
-- depends_on: {{ ref('themes_titres') }}
{{ config(materialized='table') }}

{%- set themes = lire_seed(
    'select t.theme_id, t.motif, t.exclusion, x.motif as motif_titre, x.exclusion as exclusion_titre from ' ~ ref('themes')
    ~ ' as t left join ' ~ ref('themes_titres') ~ ' as x using (theme_id) order by t.theme_id'
) %}

with textes as (
    select
        'scrutin' as type_texte,
        scrutin_uid as texte_id,
        {{ normaliser_texte("concat_ws(' | ', objet, dossier_libelle, loi_titre)") }} as titre_norm
    from {{ ref('int_elus__scrutins') }}

    union all

    select
        'dossier',
        dossier_uid,
        {{ normaliser_texte("string_agg(distinct titre, ' | ' order by titre)") }}
    from {{ ref('stg_lois__propositions') }}
    group by dossier_uid
),

trouves as (
    select
        type_texte,
        texte_id,
        list_filter([
            {%- for t in themes %}
            case when (
                (regexp_matches(titre_norm, {{ litteral(t[1]) }})
                {%- if t[2] %} and not regexp_matches(titre_norm, {{ litteral(t[2]) }}){% endif %})
                {%- if t[3] %} or regexp_matches(titre_norm, {{ litteral(t[3]) }}){% endif %}
            )
                {%- if t[4] %} and not regexp_matches(titre_norm, {{ litteral(t[4]) }}){% endif %}
                then {{ litteral(t[0]) }} end{{ "," if not loop.last }}
            {%- endfor %}
        ], lambda t: t is not null) as themes
    from textes
)

select type_texte, texte_id, unnest(themes) as theme_id
from trouves
where array_length(themes) > 0
