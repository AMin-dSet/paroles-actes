-- Who produced each document that can be compared between actors. One row per actor
-- and document:
--   media    : an outlet and its press articles (period 'presse')
--   famille  : a political family and the Assemblée speech paragraphs of its group on
--              that day; ministers are the separate actor 'Gouvernement'; non-inscrits
--              are left out (not a group)
--   personne : a person and their own speech paragraphs, whatever their role
-- Speeches are split by legislature (periods 'leg16', 'leg17'): groups, majorities and
-- agendas differ. Same source for every family and person, hence no Bluesky here
-- (no RN account among the followed ones).
with seance as (
    select
        d.document_id,
        d.jour,
        d.personne_id,
        d.role,
        g.libelle_abrege as groupe,
        case when s.legislature = 16 then 'leg16' else 'leg17' end as periode
    from {{ ref('int_corpus_documents') }} as d
    inner join {{ ref('stg_an__cr_seances') }} as s
        on split_part(d.document_id, '#', 1) = s.compte_rendu_uid
    left join {{ ref('int_an__groupes') }} as g on d.groupe_ref = g.groupe_ref
    -- one sitting of February 2021 is filed by the source under the 16th legislature
    where d.source = 'an_seance' and d.jour >= date '2022-06-28'
    -- some recent reports reuse a paragraph number for different speakers: the number is
    -- the key of the speaker lookup, so these paragraphs may be credited to the wrong
    -- person. Left out (48 paragraphs on 2026-12-20).
    qualify count(*) over (partition by d.document_id) = 1
)

select
    'media' as type_acteur,
    split_part(document_id, '#', 1) as acteur_id,
    'presse' as periode,
    document_id,
    jour
from {{ ref('int_corpus_documents') }}
where source = 'presse'

union all

select 'famille', 'Gouvernement', periode, document_id, jour
from seance
where role = 'gouvernement'

union all

select 'famille', f.famille, s.periode, s.document_id, s.jour
from seance as s
inner join {{ ref('familles_politiques') }} as f on s.groupe = f.etiquette
where s.role <> 'gouvernement'

union all

select 'personne', personne_id, periode, document_id, jour
from seance
where personne_id is not null
