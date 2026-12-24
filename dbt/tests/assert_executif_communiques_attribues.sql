-- Every executive document issued by the Présidence, the Prime Minister's office or the
-- ministry of Foreign Affairs is given to at least one member of the executive (a
-- speaker, or the holder of the office for a communiqué without a speaker).
select c.document_id, d.type_emetteur
from {{ ref('int_corpus_documents') }} as c
inner join {{ ref('stg_dila__discours') }} as d on d.discours_id = c.document_id
where c.source = 'dila'
    and d.type_emetteur in ('Présidence de la République', 'Président de la République',
                            'Premier ministre', 'Services du Premier ministre',
                            'Ministère des affaires étrangères')
    and c.document_id not in (select discours_id from {{ ref('int_executif__documents') }})
