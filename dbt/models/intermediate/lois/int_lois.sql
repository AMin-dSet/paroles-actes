-- Laws enacted since July 2022, one row per law, from three official sources that
-- complete each other: legislative files of the Assemblée (AN), files of Légifrance
-- (DOLE, without most international agreements), Journal officiel (JO, last days only).
-- The file of the Assemblée is found, in this order, by
--   1. promulgation : the file itself names the law;
--   2. legifrance   : DOLE links to the file;
--   3. travaux      : the "travaux préparatoires" printed in the Journal officiel give the
--                     numbers of the bills, reports and adopted texts of the Assemblée.
{{ config(materialized='table') }}

with numeros as (
    select loi_numero as numero, loi_date as date_loi from {{ ref('stg_lois__dossiers') }}
    where loi_numero is not null
    union
    select numero, date_loi from {{ ref('stg_lois__dole') }}
    union
    select numero, date_loi from {{ ref('stg_lois__jo') }}
),

lois as (
    select numero, max(date_loi) as date_loi
    from numeros
    group by numero
    having max(date_loi) >= date '2022-07-01'
),

par_promulgation as (
    select loi_numero as numero, dossier_uid, 1 as rang, 0 as n
    from {{ ref('stg_lois__dossiers') }}
    where loi_numero is not null
),

liens_dole as (
    select
        numero,
        lower(regexp_extract(lien ->> 'url', '/dossiers/(?:alt/)?([^/?#]+?)(?:\.asp)?/?(?:[?#].*)?$', 1)) as cle
    from (select numero, unnest(cast(liens as json[])) as lien from {{ ref('stg_lois__dole') }})
    where lien ->> 'url' like '%assemblee-nationale.fr%/dossiers/%'
),

par_legifrance as (
    select l.numero, d.dossier_uid, 2 as rang, 0 as n
    from liens_dole as l
    inner join {{ ref('stg_lois__dossiers') }} as d
        on l.cle = d.chemin or upper(l.cle) = d.dossier_uid
),

textes_dossiers as (
    -- 'PIONANR5L17B2892' -> 'B2892'; 'PIONANR5L17BTA0352' -> 'BTA0352'
    select distinct dossier_uid, regexp_extract(texte, 'ANR5L\d+(BTA\d+|B\d+)$', 1) as texte
    from (select dossier_uid, unnest(textes) as texte from {{ ref('stg_lois__actes') }})
),

par_travaux as (
    select j.numero, t.dossier_uid, 3 as rang, count(*) as n
    from (select distinct numero, unnest(textes_an) as texte from {{ ref('stg_lois__jo') }}) as j
    inner join textes_dossiers as t using (texte)
    group by all
),

dossiers as (
    select numero, dossier_uid, rang
    from (
        select * from par_promulgation
        union all select * from par_legifrance
        union all select * from par_travaux
    )
    -- same number in two legislatures: the file sharing most texts, then the latest
    qualify row_number() over (partition by numero order by rang, n desc, dossier_uid desc) = 1
),

titres as (
    select
        l.numero,
        l.date_loi,
        coalesce(j.date_publication, d.jo_date) as date_publication,
        x.dossier_uid,
        case x.rang when 1 then 'promulgation' when 2 then 'legifrance' when 3 then 'travaux' end
            as lien_dossier,
        -- what follows the number and the date: "visant à …", "relative à …", "de finances …"
        trim(regexp_replace(
            coalesce(j.titre, o.titre, d.loi_titre),
            '^.*?n° ?\d{4}-\d+ du \d{1,2}(er)? \S+ \d{4}\s*', '', 'i'
        )) as objet,
        coalesce(j.titre, o.titre) as titre_source,
        o.expose_motifs,
        o.liens
    from lois as l
    left join {{ ref('stg_lois__jo') }} as j using (numero)
    left join {{ ref('stg_lois__dole') }} as o using (numero)
    left join dossiers as x using (numero)
    left join {{ ref('stg_lois__dossiers') }} as d on x.dossier_uid = d.dossier_uid
)

select
    t.numero,
    t.date_loi,
    t.date_publication,
    t.objet,
    t.titre_source,
    -- "Moderniser et rééquilibrer…" or "Loi de finances pour 2026"
    case
        when t.objet_infinitif is not null
            then upper(substring(t.objet_infinitif, 1, 1)) || substring(t.objet_infinitif, 2)
        else 'Loi ' || t.objet
    end as titre,
    t.dossier_uid,
    t.lien_dossier,
    d.titre as titre_dossier,
    d.legislature,
    d.initiateurs,
    regexp_matches({{ normaliser_texte('t.objet') }},
        '^(autorisant|portant) (la ratification|l.approbation|l.adhesion|l.accession)') as accord_international,
    -- same address for every law: /eli/loi/2026/12/23/2026-1238/jo/texte
    'https://www.legifrance.gouv.fr/eli/loi/' || year(t.date_loi) || '/' || month(t.date_loi) || '/'
        || day(t.date_loi) || '/' || t.numero || '/jo/texte' as url_legifrance,
    'https://www.assemblee-nationale.fr/dyn/' || d.legislature || '/dossiers/'
        || coalesce(d.chemin, d.dossier_uid) as url_dossier_an,
    replace(d.senat_url, 'http://', 'https://') as url_dossier_senat,
    if(array_length(t.expose_motifs) > 0, t.expose_motifs, p.expose_motifs) as expose_motifs,
    coalesce(t.liens, p.liens) as liens
from (
    -- "visant à soutenir … et à simplifier …" -> "soutenir … et simplifier …"
    select *, case when regexp_matches(objet, '^(visant|tendant) à ', 'i') then regexp_replace(
        regexp_replace(objet, '^\S+ à ', ''),
        '(,| et| ou) à (ne pas |mieux |y |en )?(\w+(?:er|ir|re|oir))\b', '\1 \2\3', 'g'
    ) end as objet_infinitif
    from titres
) as t
left join {{ ref('stg_lois__dossiers') }} as d using (dossier_uid)
left join {{ ref('stg_lois__dole_projets') }} as p on p.cle_dossier in (d.chemin, lower(d.dossier_uid))
qualify row_number() over (partition by t.numero order by array_length(p.expose_motifs) desc nulls last) = 1
