-- Every reference of an event points to a document present in our sources; a text
-- must be on the agenda of a sitting on the event's day (the date and the link
-- come from that sitting).
select evenement_id, reference_type, reference
from {{ ref('evenements') }} as e
where (reference_type = 'an_scrutin'
        and reference not in (select scrutin_uid from {{ ref('stg_an__scrutins') }}))
    or (reference_type = 'an_texte' and reference is not null
        and not exists (
            select 1
            from {{ ref('stg_an__cr_points') }} as p
            inner join {{ ref('stg_an__cr_seances') }} as s using (compte_rendu_uid)
            where p.num_texte = try_cast(e.reference as integer)
                and s.jour_seance = e.date_debut))
    or (reference_type = 'youtube'
        and reference not in (select video_id from {{ ref('stg_youtube__videos') }}))
    or (reference_type = 'dila'
        and reference not in (select split_part(url, '?', 1) from {{ ref('stg_dila__discours') }}))
