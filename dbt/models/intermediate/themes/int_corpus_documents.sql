-- Every dated document of every source, in one shape, for theme and term counts.
--   an_seance   : a speech paragraph in the Assemblée (chairing and interruptions
--                 excluded), with the speaker's role and group on that day
--   an_textes   : a text under discussion in a sitting (agenda title)
--   an_scrutins : a public vote (title and legislative file)
--   dila        : an executive speech, interview or communiqué (title, themes,
--                 descriptors indexed by vie-publique.fr), except the speeches in a
--                 sitting of the Assemblée (int_dila__doublons_seance). The speakers'
--                 functions are taken out of the title: "Déclaration de Mme X,
--                 ministre de l'agriculture, sur la Russie" is not about agriculture
--   youtube     : a video title
--   presse      : a press article (title and publisher summary, RSS since 2026-12)
--   bluesky     : a public post of a followed account (person or party), with, for a
--                 deputy, their AN group on that day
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

fonctions_dila as (
    -- speakers' functions, normalised, longest first (a short one may sit inside a
    -- longer one); very short ones ("Ministre") are left: removing them could cut words
    select discours_id, list(fonction order by length(fonction) desc) as fonctions
    from (
        select distinct discours_id, {{ normaliser_texte('qualite') }} as fonction
        from {{ ref('stg_dila__intervenants') }}
        where length(qualite) > 8
    )
    group by discours_id
),

dila as (
    select
        'dila' as source,
        d.discours_id as document_id,
        d.date_prononciation as jour,
        null, null, null, null,
        concat_ws(' | ',
            -- then any function left in a shorter or differently punctuated form
            -- (", ministre chargé des transports, à RTL…"), up to the next segment
            regexp_replace(
                list_reduce(
                    list_prepend({{ normaliser_texte('d.titre') }}, coalesce(f.fonctions, [])),
                    lambda titre, fonction: replace(titre, fonction, '')
                ),
                '(, | et )(ministres?|secretaire d.etat|garde des sceaux|porte-parole du gouvernement|premiere? ministre|haute?-commissaire)\b[^,|]*(, (charge|chargee|aupres|delegue|deleguee|des|de la|du|de l.|d.|et)\b[^,|]*)*',
                ',', 'g'
            ),
            array_to_string(d.thematiques, ' | '),
            array_to_string(d.descripteurs, ' | ')) as texte
    from {{ ref('stg_dila__discours') }} as d
    left join fonctions_dila as f using (discours_id)
    where d.date_prononciation >= date '2022-06-01'
        -- speeches in a sitting of the Assemblée are already in an_seance
        and d.discours_id not in (select discours_id from {{ ref('int_dila__doublons_seance') }})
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
    where coalesce(date_publication, premiere_collecte) >= cast(date '2026-12-01' as timestamptz)
),

groupes_an as (
    select m.acteur_ref as personne_id, m.organe_ref as groupe_ref, m.date_debut, m.date_fin
    from {{ ref('stg_an__mandats') }} as m
    inner join {{ ref('int_an__groupes') }} as g on m.organe_ref = g.groupe_ref
    where m.type_organe = 'GP'
),

bluesky as (
    select
        'bluesky' as source,
        b.uri as document_id,
        b.jour,
        b.personne_id,
        case when b.type_acteur = 'parti' then 'parti' else 'compte' end as role,
        a.groupe_ref,
        g.groupe_label,
        b.texte
    from {{ ref('stg_bluesky__posts') }} as b
    left join groupes_an as a
        on b.personne_id = a.personne_id
        and b.jour >= a.date_debut
        and (a.date_fin is null or b.jour <= a.date_fin)
    left join {{ ref('int_an__groupes') }} as g on a.groupe_ref = g.groupe_ref
    qualify row_number() over (partition by b.uri order by a.date_debut desc) = 1
),

tous as (
    select * from an_seance
    union all select * from an_textes
    union all select * from an_scrutins
    union all select * from dila
    union all select * from youtube
    union all select * from presse
    union all select * from bluesky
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
