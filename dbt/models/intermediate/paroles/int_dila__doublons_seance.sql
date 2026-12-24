-- Documents of the discours publics collection that are speeches in a public sitting of
-- the Assemblée nationale, hence already in the sitting reports (source an_seance of
-- int_corpus_documents): the title or the circumstance names the Assemblée nationale (a
-- title cut by the source at about 250 characters may end on "à l'Assembl…"), it is not
-- a committee hearing, and one of its speakers has paragraphs in a sitting that day.
-- One row per document. Known gap: a speaker filed by the Assemblée under a negative id
-- (François Bayrou as Prime Minister, see docs/sources.md) is not matched.
with paroles_seance as (
    select distinct
        o.personne_id,
        i.jour_seance as jour
    from {{ ref('stg_an__cr_interventions') }} as i
    inner join {{ ref('int_an__cr_orateurs') }} as o using (compte_rendu_uid, ordre_absolu_seance)
    where o.role <> 'presidence' and not o.interruption
),

documents as (
    select
        discours_id,
        date_prononciation,
        titre,
        lower(titre || ' ' || coalesce(circonstance, '')) as texte
    from {{ ref('stg_dila__discours') }}
)

select
    d.discours_id,
    d.date_prononciation,
    list(distinct p.personne_id order by p.personne_id) as personnes
from documents as d
inner join {{ ref('int_dila__discours_personnes') }} as p using (discours_id)
inner join paroles_seance as s
    on s.personne_id = p.personne_id and s.jour = d.date_prononciation
where (
        regexp_matches(d.texte, 'assembl.e nationale')
        or (length(d.titre) >= 245 and regexp_matches(lower(d.titre), 'l.assembl[a-zé]*( n[a-z]*)?$'))
    )
    and not regexp_matches(d.texte, 'audition|commission|d.l.gation|mission d.information')
group by all
