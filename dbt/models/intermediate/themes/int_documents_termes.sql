-- Terms used in each document that mentions at least one theme (press articles on the
-- comparable text, speech paragraphs): one row per document and term.
-- Terms: content words, pairs of adjacent content words, and pairs linked by de, du, à…
-- ("droit d'asile"). Words of the seed mots_vides are left out, punctuation breaks
-- expressions, and terms found in very few documents are dropped (they cannot set anyone
-- apart). terme_num is an integer key, only stable within one build.
-- Kept apart from mart_themes_vocabulaire so that the memory of the word lists is freed
-- before the counts (the whole in one query needs more than 4 GB).
{{ config(
    materialized='table',
    pre_hook="set preserve_insertion_order = false",
    post_hook="reset preserve_insertion_order"
) }}

with ids as (
    select document_id, any_value(periode) as periode
    from {{ ref('int_acteurs__documents_themes') }}
    group by document_id
),

textes as (
    select ids.document_id, ids.periode, i.texte
    from {{ ref('stg_an__cr_interventions') }} as i
    inner join ids on ids.document_id = i.compte_rendu_uid || '#' || i.ordre_absolu_seance
    union all
    -- same cut as the comparable text, accents kept for display
    select
        ids.document_id,
        ids.periode,
        coalesce(p.titre, '') || ' . '
        || left(coalesce(p.resume, ''), {{ var('longueur_resume_comparable', 200) }})
    from {{ ref('stg_presse__articles') }} as p
    inner join ids on ids.document_id = p.media_id || '#' || p.url
),

documents as materialized (
    select
        document_id,
        periode,
        regexp_extract_all(
            -- the one surname split by the stop words that matters here
            -- (often with a non-breaking space, which \s does not match)
            regexp_replace(lower(replace(texte, '’', '''')), '\ble[\s\x{00A0}\x{202F}]+pen\b', 'le-pen', 'g'),
            '\p{L}+(?:-\p{L}+)*|[.,;:!?…«»"()|]'
        ) as mots
    from textes
),

mots_pleins as materialized (
    select mot
    from (select distinct unnest(mots) as mot from documents)
    where length(mot) >= 3
        and mot not in (select mot from {{ ref('mots_vides') }})
        -- inverted pronouns: "est-ce", "a-t-il", "dites-vous"
        and not regexp_matches(mot, '-(t-)?(ils?|elles?|on|je|nous|vous|ce|là|ci|moi|les?|la|y|en)$')
),

-- every word with the next two: no window function, the lists are unnested side by side
suites as (
    select
        document_id, periode,
        unnest(mots) as m0, unnest(mots[2:]) as m1, unnest(mots[3:]) as m2
    from documents
),

-- at most one expression starts on each word: the pair, else the linked pair
grammes as (
    select
        s.document_id,
        s.periode,
        unnest([
            s.m0,
            case
                when b.mot is not null then s.m0 || ' ' || s.m1
                when c.mot is not null and s.m1 in ('de', 'd', 'du', 'des', 'à', 'au', 'aux', 'en')
                    then s.m0 || ' ' || s.m1 || case when s.m1 = 'd' then '''' else ' ' end || s.m2
            end
        ]) as terme
    from suites as s
    inner join mots_pleins as a on s.m0 = a.mot
    left join mots_pleins as b on s.m1 = b.mot
    left join mots_pleins as c on s.m2 = c.mot
),

termes as materialized (
    select document_id, periode, terme from grammes where terme is not null
),

vocabulaire as materialized (
    select
        periode, terme,
        cast(row_number() over (order by periode, terme) as integer) as terme_num
    from termes
    group by periode, terme
    having count(*) >= case
        when periode = 'presse' then {{ var('min_documents_terme', 3) }}
        else {{ var('min_documents_terme_seance', 10) }}
    end
)

select distinct t.document_id, v.terme_num, replace(v.terme, 'le-pen', 'le pen') as terme
from termes as t
inner join vocabulaire as v on t.periode = v.periode and t.terme = v.terme
