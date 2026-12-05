-- Political guests of media and creator channels, by political family: for each
-- channel, the share of its guest appearances (video × person) per family.
-- Only within-channel shares are meaningful: detection depends on how each channel
-- writes its titles and descriptions (recall about 25 %, docs/methodologie/invites_youtube.md),
-- so raw counts are not comparable across channels.
with invites as (
    select
        i.chaine_id,
        i.video_id,
        i.personne_id,
        case
            when p.groupe is not null and p.groupe not in ('NI', 'NIPOL') then p.groupe
            else p.parti
        end as etiquette
    from {{ ref('int_youtube__invites') }} as i
    inner join {{ ref('chaines_youtube') }} as s on i.chaine_id = s.chaine_id
    inner join {{ ref('int_personnes') }} as p on i.personne_id = p.personne_id
    where i.invite and s.type_acteur in ('media', 'createur')
),

classes as (
    select
        i.*,
        coalesce(f.famille, 'non classé') as famille,
        coalesce(f.ordre, 999) as ordre_famille
    from invites as i
    left join {{ ref('familles_politiques') }} as f on i.etiquette = f.etiquette
),

par_famille as (
    select
        chaine_id,
        famille,
        any_value(ordre_famille) as ordre_famille,
        count(*) as apparitions,
        count(distinct personne_id) as personnes,
        string_agg(distinct personne_id, '|' order by personne_id) as personnes_ids
    from classes
    group by chaine_id, famille
)

select
    f.chaine_id,
    c.nom as chaine,
    f.famille,
    f.ordre_famille,
    f.apparitions,
    f.personnes,
    sum(f.apparitions) over (partition by f.chaine_id) as apparitions_chaine,
    f.apparitions / sum(f.apparitions) over (partition by f.chaine_id) as part,
    sum(f.apparitions) over (partition by f.chaine_id) >= {{ var('min_invites_chaine', 20) }}
        as donnees_suffisantes,
    f.personnes_ids
from par_famille as f
inner join {{ ref('stg_youtube__chaines') }} as c on f.chaine_id = c.chaine_id
