-- No speech in a sitting of the Assemblée is counted twice: the executive documents of
-- the corpus never include a document already present in the sitting reports.
select c.document_id
from {{ ref('int_corpus_documents') }} as c
inner join {{ ref('int_dila__doublons_seance') }} as d on c.document_id = d.discours_id
where c.source = 'dila'
