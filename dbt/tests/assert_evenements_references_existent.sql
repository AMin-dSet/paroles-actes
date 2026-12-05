-- Every reference of an event points to a document present in our sources.
select evenement_id, reference_type, reference
from {{ ref('evenements') }} as e
where (reference_type = 'an_scrutin'
        and reference not in (select scrutin_uid from {{ ref('stg_an__scrutins') }}))
    or (reference_type = 'an_texte' and reference is not null
        and try_cast(reference as integer) not in (
            select num_texte from {{ ref('stg_an__cr_points') }} where num_texte is not null))
    or (reference_type = 'youtube'
        and reference not in (select video_id from {{ ref('stg_youtube__videos') }}))
    or (reference_type = 'dila'
        and reference not in (select split_part(url, '?', 1) from {{ ref('stg_dila__discours') }}))
