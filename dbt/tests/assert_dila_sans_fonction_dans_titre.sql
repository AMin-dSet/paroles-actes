-- The title of an executive document, as compared with the theme patterns, no longer
-- names the speaker's function: "…, ministre de l'agriculture, sur la Russie" would
-- count the document in agriculture whatever its subject.
select document_id, split_part(texte_norm, ' | ', 1) as titre
from {{ ref('int_corpus_documents') }}
where source = 'dila'
    and regexp_matches(
        split_part(texte_norm, ' | ', 1),
        '(, | et )(ministre|secretaire d.etat|garde des sceaux|porte-parole du gouvernement)\b'
    )
