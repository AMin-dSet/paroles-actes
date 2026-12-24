-- The path of each law, one row per dated event: first bill, votes of each chamber,
-- joint committee (CMP), Conseil constitutionnel, promulgation. From the file of the
-- Assemblée; for the latest laws, whose file is not up to date yet, completed by the
-- readings printed in the Journal officiel (source 'jo').
-- The source often says "modifié" when the Senate adopts a text unchanged. Both chambers
-- must adopt the same text, so the last vote before the promulgation cannot have modified
-- it: resultat is then "adopté sans modification" and resultat_corrige is true.
with actes as (
    select l.numero, a.*
    from {{ ref('int_lois') }} as l
    inner join {{ ref('stg_lois__actes') }} as a using (dossier_uid)
    where a.date_acte is not null
),

depots as (
    select numero, date_acte, ordre, lecture, organe_ref, statut, scrutins, 'depot' as type_etape
    from actes
    where code_acte like '%-DEPOT' and lecture in ('AN1', 'SN1')
    qualify row_number() over (partition by numero order by date_acte, ordre) = 1
),

decisions as (
    select
        numero, date_acte, ordre, lecture, organe_ref, statut, scrutins,
        case
            when code_acte like '%-DEBATS%-DEC' then 'lecture'
            when code_acte = 'CMP-DEC' then 'cmp'
            when code_acte = 'CC-CONCLUSION' then 'conseil_constitutionnel'
        end as type_etape
    from actes
    where code_acte like '%-DEBATS%-DEC' or code_acte in ('CMP-DEC', 'CC-CONCLUSION')
),

dossier as (
    select
        numero,
        date_acte as date_etape,
        ordre,
        type_etape,
        -- the chamber is the body that decided: the Senate and the Congress have one id,
        -- the Assemblée one per legislature
        case
            when type_etape in ('cmp', 'conseil_constitutionnel') then null
            when type_etape = 'depot' then if(lecture = 'SN1', 'Sénat', 'Assemblée nationale')
            when organe_ref = 'PO78718' then 'Sénat'
            when organe_ref = 'PO696255' then 'Congrès du Parlement'
            else 'Assemblée nationale'
        end as chambre,
        lecture,
        statut as resultat,
        scrutins,
        'dossier' as source
    from (select * from depots union all select * from decisions)
),

jo as (
    select
        l.numero,
        try_cast(j ->> 'date' as date) as date_etape,
        1000 + row_number() over (partition by l.numero order by try_cast(j ->> 'date' as date)) as ordre,
        case when j ->> 'chambre' = 'Conseil constitutionnel' then 'conseil_constitutionnel'
            else 'lecture' end as type_etape,
        nullif(j ->> 'chambre', 'Conseil constitutionnel') as chambre,
        -- after an agreement of the joint committee, the chambers vote on its text
        case when j ->> 'chambre' <> 'Conseil constitutionnel' and exists (
            select 1 from dossier as c
            where c.numero = l.numero and c.type_etape = 'cmp' and c.resultat = 'Accord'
                and c.date_etape <= try_cast(j ->> 'date' as date)
        ) then 'CMP' end as lecture,
        case when j ->> 'chambre' <> 'Conseil constitutionnel' then 'adopté' end as resultat,
        cast([] as varchar[]) as scrutins,
        'jo' as source
    from (select numero, unnest(cast(lectures as json[])) as j from {{ ref('stg_lois__jo') }}) as x
    inner join {{ ref('int_lois') }} as l using (numero)
    -- the file already tells the event
    where not exists (
        select 1 from dossier as d
        where d.numero = l.numero
            and d.date_etape = try_cast(j ->> 'date' as date)
            and d.type_etape <> 'depot'
            and d.chambre is not distinct from nullif(j ->> 'chambre', 'Conseil constitutionnel')
    )
),

votes as (
    select
        *,
        type_etape = 'lecture' and row_number() over (
            partition by numero, type_etape order by date_etape desc, ordre desc
        ) = 1 as dernier_vote
    from (select * from dossier union all select * from jo)
)

select
    * exclude (dernier_vote, resultat),
    if(dernier_vote and regexp_matches(resultat, '^(modifi|adoptée? avec modif)'),
        'adopté sans modification', resultat) as resultat,
    coalesce(dernier_vote and regexp_matches(resultat, '^(modifi|adoptée? avec modif)'), false)
        as resultat_corrige
from votes
union all by name
select
    numero, date_loi as date_etape, 9999 as ordre, 'promulgation' as type_etape, 'PROM' as lecture,
    cast([] as varchar[]) as scrutins, 'loi' as source, false as resultat_corrige
from {{ ref('int_lois') }}
