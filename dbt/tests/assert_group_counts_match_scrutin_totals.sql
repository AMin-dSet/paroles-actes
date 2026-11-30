-- Ingestion check: the per-deputy votes add up to the official totals of each
-- roll call (pour, contre). Scrutins without group breakdown (PO0) included.
{{ config(severity='warn') }}
with v as (
    select
        scrutin_uid,
        count(*) filter (where position = 'pour') as n_pour,
        count(*) filter (where position = 'contre') as n_contre
    from {{ ref('stg_an__votes') }}
    group by scrutin_uid
)
select s.scrutin_uid, s.nb_pour, v.n_pour, s.nb_contre, v.n_contre
from {{ ref('stg_an__scrutins') }} as s
inner join v using (scrutin_uid)
where s.nb_pour <> v.n_pour or s.nb_contre <> v.n_contre
