-- Changes of position: for each person and proposition, a position that differs from
-- the person's previous one (statements and votes in date order; "ambigu" left out).
--   revirement      : pour <-> contre
--   inflechissement : any other change (towards or from "sous_conditions" or
--                     "abstention")
-- Each change comes with both sides side by side (date, source, office, group,
-- reference, quote or vote) and the events of the chronology on the proposition's
-- themes in between. A change is not an inconsistency: the office, the context, the
-- text or the information may have changed. No score, no ranking. meme_sequence flags
-- changes within a week (same debate), par_delegation a vote cast by a colleague.
with positions as (
    select
        *,
        lag(position) over w as position_avant,
        lag(jour) over w as jour_avant,
        lag(source) over w as source_avant,
        lag(fonction) over w as fonction_avant,
        lag(role) over w as role_avant,
        lag(groupe) over w as groupe_avant,
        lag(par_delegation) over w as par_delegation_avant,
        lag(reference_type) over w as reference_type_avant,
        lag(reference) over w as reference_avant,
        lag(extrait) over w as extrait_avant
    from {{ ref('int_positions') }}
    where position <> 'ambigu'
    window w as (partition by personne_id, proposition_id order by jour, source, reference)
),

changements as (
    select *
    from positions
    where position_avant is not null and position <> position_avant
),

evenements as (
    select
        c.personne_id,
        c.proposition_id,
        c.jour,
        c.reference,
        string_agg(
            strftime(e.date_debut, '%d/%m/%Y') || ' ' || e.libelle, ' ; ' order by e.date_debut
        ) as evenements_intervalle
    from changements as c
    inner join {{ ref('positions_propositions') }} as p on c.proposition_id = p.proposition_id
    inner join {{ ref('evenements') }} as e
        on list_has_any(string_split(e.themes, '|'), string_split(p.themes, '|'))
        and e.date_debut > c.jour_avant
        and e.date_debut <= c.jour
    group by all
)

select
    c.personne_id,
    c.personne,
    c.proposition_id,
    case
        when list_sort([c.position_avant, c.position]) = ['contre', 'pour'] then 'revirement'
        else 'inflechissement'
    end as type_changement,
    c.jour_avant,
    c.position_avant,
    c.source_avant,
    c.fonction_avant,
    c.groupe_avant,
    c.reference_type_avant,
    c.reference_avant,
    c.extrait_avant,
    c.jour as jour_apres,
    c.position as position_apres,
    c.source as source_apres,
    c.fonction as fonction_apres,
    c.groupe as groupe_apres,
    c.reference_type as reference_type_apres,
    c.reference as reference_apres,
    c.extrait as extrait_apres,
    date_diff('day', c.jour_avant, c.jour) as n_jours,
    -- a deputy who joins the government or leaves it, or a minister who changes
    -- portfolio (a deputy's change of group is changement_groupe)
    coalesce(
        c.role_avant = 'gouvernement' and c.role = 'gouvernement' and c.fonction_avant <> c.fonction
        or (c.role_avant = 'gouvernement') <> (c.role = 'gouvernement'),
        false
    ) as changement_fonction,
    coalesce(c.groupe_avant <> c.groupe, false) as changement_groupe,
    -- both sides within a week: usually the same debate (a vote on a deletion
    -- amendment then on the article, a statement then a vote), read with care
    date_diff('day', c.jour_avant, c.jour) <= 7 as meme_sequence,
    coalesce(c.par_delegation_avant, false) or coalesce(c.par_delegation, false) as par_delegation,
    e.evenements_intervalle
from changements as c
left join evenements as e
    on c.personne_id = e.personne_id
    and c.proposition_id = e.proposition_id
    and c.jour = e.jour
    and c.reference = e.reference
