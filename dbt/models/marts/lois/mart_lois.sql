-- Laws enacted since July 2022 and how the Assemblée adopted them. The last decision of
-- the Assemblée (or of the Congress, for a revision of the Constitution) is
--   scrutin     : a public vote on the whole text, with the name of each voter;
--   main_levee  : a show of hands, of which no count is kept;
--   article_49_3: considered adopted without a vote (Constitution, article 49, al. 3).
with decisions as (
    select
        numero,
        date_etape,
        chambre,
        resultat,
        regexp_matches(coalesce(resultat, ''), 'article 49, alinéa 3') as par_49_3
    from {{ ref('int_lois__etapes') }}
    where type_etape = 'lecture' and chambre <> 'Sénat'
    qualify row_number() over (partition by numero order by date_etape desc, ordre desc) = 1
),

ensembles as (
    -- "l'article unique" and "l'ensemble" of the same text can be voted the same day: the
    -- vote named by the file, then the last one
    select s.numero, s.date_scrutin, s.scrutin_uid
    from {{ ref('int_lois__scrutins') }} as s
    inner join {{ ref('int_an__scrutins_types') }} as t using (scrutin_uid)
    where t.type_scrutin = 'ensemble'
    qualify row_number() over (
        partition by s.numero, s.date_scrutin order by s.lien = 'etape' desc, t.numero desc
    ) = 1
),

comptes as (
    select
        s.numero,
        count(*) as n_scrutins,
        count(*) filter (where t.type_scrutin in ('amendement', 'sous_amendement')) as n_amendements
    from {{ ref('int_lois__scrutins') }} as s
    inner join {{ ref('int_an__scrutins_types') }} as t using (scrutin_uid)
    group by s.numero
),

depots as (
    select l.numero, a.date_acte as date_depot, a.lecture, a.textes[1] as premier_texte
    from {{ ref('int_lois') }} as l
    inner join {{ ref('stg_lois__actes') }} as a using (dossier_uid)
    where a.code_acte in ('AN1-DEPOT', 'SN1-DEPOT')
    qualify row_number() over (partition by l.numero order by a.date_acte, a.ordre) = 1
)

select
    l.numero,
    l.titre,
    l.objet,
    l.date_loi,
    l.date_publication,
    l.accord_international,
    -- the first text says who wrote it: PRJL… a government bill, PION… a member's bill
    case
        when p.premier_texte like 'PRJL%' then 'projet'
        when p.premier_texte like 'PION%' then 'proposition'
    end as origine,
    if(p.lecture = 'SN1', 'Sénat', 'Assemblée nationale') as chambre_depot,
    p.date_depot,
    l.initiateurs,
    d.date_etape as date_decision,
    d.chambre as chambre_decision,
    case
        when d.par_49_3 then 'article_49_3'
        when e.scrutin_uid is not null then 'scrutin'
        when d.numero is not null then 'main_levee'
    end as mode_adoption,
    if(d.par_49_3, null, e.scrutin_uid) as scrutin_final,
    coalesce(c.n_scrutins, 0) as n_scrutins,
    coalesce(c.n_amendements, 0) as n_amendements,
    l.legislature,
    l.url_legifrance,
    l.url_dossier_an,
    l.url_dossier_senat,
    l.titre_dossier,
    r.resume,
    r.url as resume_url,
    r.date_maj as resume_date,
    r.avant_promulgation as resume_avant_promulgation,
    l.expose_motifs,
    l.liens
from {{ ref('int_lois') }} as l
left join decisions as d using (numero)
left join ensembles as e on l.numero = e.numero and d.date_etape = e.date_scrutin
left join comptes as c on l.numero = c.numero
left join depots as p on l.numero = p.numero
left join {{ ref('int_lois__resumes') }} as r on l.numero = r.numero
