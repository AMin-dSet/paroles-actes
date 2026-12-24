-- Events of the seed, with the document their "source" link points to (lien_type,
-- lien_ref). A text under discussion (an_texte) is dated by its sitting: the link
-- goes to the report of the first sitting of that day with the text on its agenda.
-- Every other reference is its own link.
with seances_textes as (
    select
        s.jour_seance,
        p.num_texte,
        arg_min(s.compte_rendu_uid, s.num_seance) as compte_rendu_uid
    from {{ ref('stg_an__cr_points') }} as p
    inner join {{ ref('stg_an__cr_seances') }} as s using (compte_rendu_uid)
    where p.num_texte is not null
    group by all
)

select
    e.*,
    case when e.reference_type = 'an_texte' then 'an_seance' else e.reference_type end
        as lien_type,
    case when e.reference_type = 'an_texte' then t.compte_rendu_uid else e.reference end
        as lien_ref
from {{ ref('evenements') }} as e
left join seances_textes as t
    on e.reference_type = 'an_texte'
    and t.num_texte = try_cast(e.reference as integer)
    and t.jour_seance = e.date_debut
