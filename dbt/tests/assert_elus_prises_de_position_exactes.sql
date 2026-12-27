-- Every sentence shown on the page of a deputy is in the paragraph it links to, word for
-- word, and that paragraph is theirs.
select p.document_id, p.rang
from {{ ref('mart_elus_prises_de_position') }} as p
left join {{ ref('stg_an__cr_interventions') }} as i
    on split_part(p.document_id, '#', 1) = i.compte_rendu_uid
    and try_cast(split_part(p.document_id, '#', 2) as integer) = i.ordre_absolu_seance
left join {{ ref('int_corpus_documents') }} as d
    on p.document_id = d.document_id and d.source = 'an_seance'
where i.texte is null
    or strpos(i.texte, p.phrase) = 0
    or d.personne_id is distinct from p.personne_id
