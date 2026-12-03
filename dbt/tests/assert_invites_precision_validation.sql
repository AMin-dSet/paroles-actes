{{ config(static_analysis='off') }}
-- Regression test: on the validation set of the hand-checked sample
-- (data/gold/youtube_invites_echantillon.csv, jeu = validation), at least 80 % of the
-- mentions predicted as speaking must really be guests or relayed speech.
-- dbt runs from dbt/. Returns a row (failure) when precision drops below 0.8.
with g as (
    select g.role_verifie, i.invite
    from read_csv('../data/gold/youtube_invites_echantillon.csv', all_varchar = true) as g
    inner join {{ ref('int_youtube__invites') }} as i using (video_id, personne_id)
    where g.jeu = 'validation' and g.role_verifie <> 'incertain' and i.invite
)

select
    count(*) filter (where role_verifie in ('invite', 'extrait')) / count(*) as precision
from g
having count(*) filter (where role_verifie in ('invite', 'extrait')) / count(*) < 0.8
