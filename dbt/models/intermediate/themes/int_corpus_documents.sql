-- Every dated document of every source, in one shape, for theme and term counts.
--   an_seance   : a speech paragraph in the Assemblée (chairing and interruptions
--                 excluded), with the speaker's role and group on that day
--   an_textes   : a text under discussion in a sitting (agenda title)
--   an_scrutins : a public vote (title and legislative file)
--   dila        : an executive speech, interview or communiqué (title, themes,
--                 descriptors indexed by vie-publique.fr)
--   youtube     : a video title
--   presse      : a press article (title and publisher summary, RSS since 2026-12)
-- texte_norm is normalised once here (normaliser_texte).
{{ config(materialized='table') }}

with an_seance as (
    select
        'an_seance' as source,
        i.compte_rendu_uid || '#' || i.ordre_absolu_seance as document_id,
        i.jour_seance as jour,
        o.personne_id,
        o.role,
        o.groupe_ref,
        o.groupe_label,
        i.texte
    from {{ ref('stg_an__cr_interventions') }} as i
    inner join {{ ref('int_an__cr_orateurs') }} as o using (compte_rendu_uid, ordre_absolu_seance)
    where o.role <> 'presidence' and not o.interruption
),

an_textes as (
    select
        'an_textes' as source,
        p.compte_rendu_uid || '#pt' || p.valeur_ptsodj as document_id,
        s.jour_seance as jour,
        null as personne_id, null as role, null as groupe_ref, null as groupe_label,
        p.titre as texte
    from {{ ref('stg_an__cr_points') }} as p
    inner join {{ ref('stg_an__cr_seances') }} as s using (compte_rendu_uid)
),

an_scrutins as (
    select
        'an_scrutins' as source,
        scrutin_uid as document_id,
        date_scrutin as jour,
        null, null, null, null,
        concat_ws(' | ', titre, dossier_libelle) as texte
    from {{ ref('stg_an__scrutins') }}
),

dila as (
    select
        'dila' as source,
        discours_id as document_id,
        date_prononciation as jour,
        null, null, null, null,
        concat_ws(' | ', titre, array_to_string(thematiques, ' | '),
            array_to_string(descripteurs, ' | ')) as texte
    from {{ ref('stg_dila__discours') }}
    where date_prononciation >= date '2022-06-01'
),

youtube as (
    select
        'youtube' as source,
        video_id as document_id,
        cast(date_publication as date) as jour,
        null, null, null, null,
        titre as texte
    from {{ ref('stg_youtube__videos') }}
),

presse as (
    select
        'presse' as source,
        media_id || '#' || url as document_id,
        cast(coalesce(date_publication, premiere_collecte) as date) as jour,
        null, null, null, null,
        concat_ws(' | ', titre, resume) as texte
    from {{ ref('stg_presse__articles') }}
    where coalesce(date_publication, premiere_collecte) >= date '2026-12-01'
),

tous as (
    select * from an_seance
    union all select * from an_textes
    union all select * from an_scrutins
    union all select * from dila
    union all select * from youtube
    union all select * from presse
)

select
    source,
    document_id,
    jour,
    date_trunc('month', jour) as mois,
    date_trunc('quarter', jour) as trimestre,
    personne_id,
    role,
    groupe_ref,
    groupe_label,
    {{ normaliser_texte("coalesce(texte, '')") }} as texte_norm
from tous
where jour is not null and texte is not null
