-- Sentences where a member of each party says where they stand on a theme (see
-- int_elus__prises_de_position).
-- au_nom_du_groupe: the sentence commits the group: "notre groupe", "au nom du groupe",
-- "nous voterons", or the group named by one of its members ("le groupe Horizons votera",
-- "les députés socialistes", "le Rassemblement national s'oppose": seed partis,
-- designations). The others are those of one member.
{{ config(materialized='table') }}

with phrases as (
    select
        d.parti_id,
        n.designations,
        p.personne_id,
        p.document_id,
        p.rang,
        p.jour,
        p.theme_id,
        p.type_position,
        p.phrase,
        {{ normaliser_texte('p.phrase') }} as norme
    from {{ ref('int_elus__prises_de_position') }} as p
    inner join {{ ref('int_partis__documents') }} as d using (document_id)
    inner join {{ ref('partis') }} as n on d.parti_id = n.parti_id
)

select
    * exclude (norme, designations),
    (
        regexp_matches(norme, '\b(notre|mon) groupe\b|\bau nom (du|de notre|de mon) groupe\b|\bnous (nous )?(voterons|abstiendrons)\b')
        or regexp_matches(norme, '\b(le groupe|les (deputes|elus))( [a-z''-]+){0,4} (' || designations || ')\b')
        or regexp_matches(norme, '\b(le|la|les) (' || designations || ')( (ne|n''|y|en|se|s''|donc|aussi))?'
            || ' ?(votera|voteront|soutient|soutiennent|soutiendra|soutiendront|s''oppose|s''opposent|s''opposera|refuse|refusent|rejette|rejettent'
            || '|propose|proposent|demande|demandent|souhaite|souhaitent|defend|defendent|denonce|denoncent|exige|exigent|appelle|appellent)\b')
    )
    and not regexp_matches(norme, '\b(avis|titre) personnel\b|\bpersonnellement\b|\bengager (mon|notre) groupe\b')
    -- "ce que nous voterons": what the Assemblée will decide, not a position
    and not regexp_matches(norme, '\b(ce|j''espere|les [a-z]+) que nous voterons\b')
        as au_nom_du_groupe
from phrases
