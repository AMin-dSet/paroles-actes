-- Public votes of the Assemblée on each law. The source names the legislative file of a
-- vote only since 2025, so a vote is linked by the first rule that applies:
--   1. etape    : the file of the law names the vote, and it is a vote on a whole text
--                 (for other votes, these references are sometimes wrong);
--   2. dossier  : the vote names the file of the law, or a file merged into it, that is
--                 one whose vote on the whole text is claimed by the file of the law;
--   3. intitule : its title names a text ("… du projet de loi relatif à …") that rules 1
--                 and 2 link to one file only among those open that day;
--   4. titre_loi: the text it names has the title of one law only among those under
--                 discussion that day (laws passed without a vote on the whole text, such
--                 as the 2023 pension law);
--   5. motion   : a motion of censure voted the day the law was considered adopted (or
--                 rejected) under article 49, al. 3, when no file names it.
-- Votes after the promulgation are never linked. Rules 3 and 4 also check that the text was
-- already tabled: two budgets of the same year have the same title (August and December 2022).
{{ config(materialized='table') }}

with scrutins as (
    select
        scrutin_uid,
        legislature,
        date_scrutin,
        dossier_ref,
        -- "projet de loi de finances pour 2024", without the reading nor what follows it
        trim(regexp_replace(
            regexp_replace(
                regexp_extract({{ normaliser_texte('titre') }}, '\b((projet|proposition) de loi\b.*)$', 1),
                ' ?\((premiere|deuxieme|troisieme|nouvelle|seconde|lecture|texte|suite)\b.*$', ''
            ),
            '[^a-z0-9]+', ' ', 'g'
        )) as texte
    from {{ ref('stg_an__scrutins') }}
),

par_etape as (
    select e.scrutin_uid, min(e.dossier_uid) as dossier_uid
    from (
        select unnest(scrutins) as scrutin_uid, dossier_uid
        from {{ ref('stg_lois__actes') }}
        where lecture <> 'AN21'  -- the file of a motion of censure itself
    ) as e
    inner join {{ ref('int_an__scrutins_types') }} as t using (scrutin_uid)
    where t.type_scrutin in ('ensemble', 'motion_censure')
    group by e.scrutin_uid
    having count(distinct e.dossier_uid) = 1
),

dossiers_fusionnes as (
    select s.dossier_ref, min(e.dossier_uid) as dossier_uid
    from scrutins as s
    inner join par_etape as e using (scrutin_uid)
    where s.dossier_ref <> e.dossier_uid
    group by s.dossier_ref
    having count(distinct e.dossier_uid) = 1
),

directs as (
    select
        s.*,
        coalesce(e.dossier_uid, f.dossier_uid, s.dossier_ref) as dossier_uid,
        case when e.dossier_uid is not null then 'etape' else 'dossier' end as lien
    from scrutins as s
    left join par_etape as e using (scrutin_uid)
    left join dossiers_fusionnes as f using (dossier_ref)
    where coalesce(e.dossier_uid, s.dossier_ref) is not null
),

-- when a text is under discussion: from its first step to the promulgation
periodes as (
    select a.dossier_uid, min(a.date_acte) as ouverture, min(l.date_loi) as date_loi
    from {{ ref('stg_lois__actes') }} as a
    left join {{ ref('int_lois') }} as l using (dossier_uid)
    group by a.dossier_uid
),

intitules as (
    select distinct legislature, texte, dossier_uid
    from directs
    where texte <> ''
),

titres_lois as (
    select distinct
        legislature,
        trim(regexp_replace({{ normaliser_texte('objet') }}, '[^a-z0-9]+', ' ', 'g')) as objet,
        dossier_uid
    from {{ ref('int_lois') }}
    where dossier_uid is not null
),

par_titre as (
    select s.scrutin_uid, s.date_scrutin, i.dossier_uid, 'intitule' as lien, 2 as rang
    from scrutins as s
    inner join intitules as i using (legislature, texte)
    union all
    select s.scrutin_uid, s.date_scrutin, t.dossier_uid, 'titre_loi', 3
    from scrutins as s
    inner join titres_lois as t
        on s.legislature = t.legislature
        and regexp_replace(s.texte, '^(projet|proposition) de loi (organique |constitutionnelle )?', '') = t.objet
),

lies as (
    select scrutin_uid, date_scrutin, dossier_uid, lien, 1 as rang from directs
    union all
    select t.scrutin_uid, t.date_scrutin, min(t.dossier_uid) as dossier_uid, t.lien, t.rang
    from par_titre as t
    left join periodes as p using (dossier_uid)
    where t.date_scrutin >= coalesce(p.ouverture, t.date_scrutin)
        and t.date_scrutin <= coalesce(p.date_loi, t.date_scrutin)
    group by t.scrutin_uid, t.date_scrutin, t.lien, t.rang
    having count(distinct t.dossier_uid) = 1
),

motions as (
    select t.scrutin_uid, t.date_scrutin, min(l.dossier_uid) as dossier_uid, 'motion' as lien, 4 as rang
    from {{ ref('int_an__scrutins_types') }} as t
    inner join {{ ref('int_lois__etapes') }} as e
        on t.date_scrutin = e.date_etape and e.resultat like '%article 49, alinéa 3%'
    inner join {{ ref('int_lois') }} as l on e.numero = l.numero
    where t.type_scrutin = 'motion_censure'
    group by all
    having count(distinct l.dossier_uid) = 1
),

un_seul as (
    select * from (select * from lies union all select * from motions)
    qualify row_number() over (partition by scrutin_uid order by rang) = 1
)

select l.numero, u.scrutin_uid, u.date_scrutin, u.lien
from un_seul as u
inner join {{ ref('int_lois') }} as l using (dossier_uid)
where u.date_scrutin <= l.date_loi
