-- Bills in the legislative files of Légifrance (DOLE), with the address of their file at
-- the Assemblée: used for the latest laws, still filed as bills.
select
    dole_id,
    expose_motifs,
    cast(liens as json) as liens,
    lower(regexp_extract(lien ->> 'url', '/dossiers/(?:alt/)?([^/?#]+?)(?:\.asp)?/?(?:[?#].*)?$', 1)) as cle_dossier
from (
    select *, unnest(cast(liens as json[])) as lien
    from {{ source('lois', 'raw_lois_dole') }}
    where type in ('PROJET_LOI', 'PROPOSITION_LOI')
)
where lien ->> 'url' like '%assemblee-nationale.fr%/dossiers/%'
qualify row_number() over (partition by cle_dossier order by array_length(expose_motifs) desc, dole_id) = 1
