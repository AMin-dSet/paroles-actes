-- Summary of vie-publique.fr for each law, found by the first rule that applies:
--   1. legifrance : the file of Légifrance links to the page of the summary;
--   2. titre      : same date, and at least 70 % of the words of the official title.
-- A summary read before the promulgation describes the bill (avant_promulgation).
with liens as (
    select
        numero,
        try_cast(regexp_extract(lien ->> 'url', 'vie-publique\.fr/loi/(\d+)', 1) as integer) as texte_id
    from (select numero, unnest(cast(liens as json[])) as lien from {{ ref('int_lois') }})
    where lien ->> 'url' like '%vie-publique.fr/loi/%'
),

mots_lois as (
    select
        numero,
        date_loi,
        list_distinct(regexp_extract_all({{ normaliser_texte('objet') }}, '[a-z0-9]+')) as mots
    from {{ ref('int_lois') }}
),

mots_resumes as (
    select
        texte_id,
        date_loi,
        list_distinct(regexp_extract_all({{ normaliser_texte('titre') }}, '[a-z0-9]+')) as mots
    from {{ ref('stg_lois__resumes') }}
    where date_loi is not null
),

candidats as (
    select numero, texte_id, 'legifrance' as lien, 1 as rang, 1.0 as part_commune from liens
    union all
    select
        l.numero,
        r.texte_id,
        'titre' as lien,
        2 as rang,
        array_length(list_intersect(l.mots, r.mots)) / array_length(l.mots) as part_commune
    from mots_lois as l
    inner join mots_resumes as r using (date_loi)
    where array_length(list_intersect(l.mots, r.mots)) >= 0.7 * array_length(l.mots)
)

select
    c.numero,
    c.texte_id,
    c.lien,
    r.titre,
    r.resume,
    r.url,
    r.date_maj,
    r.date_loi is null as avant_promulgation
from candidats as c
inner join {{ ref('stg_lois__resumes') }} as r using (texte_id)
qualify row_number() over (
    partition by c.numero order by c.rang, r.date_loi is null, c.part_commune desc, c.texte_id desc
) = 1
