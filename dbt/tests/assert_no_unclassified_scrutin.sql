-- Every roll call should match a type rule; new title shapes show up here.
{{ config(severity='warn') }}
select scrutin_uid, titre
from {{ ref('int_an__scrutins_types') }}
where type_scrutin = 'autre'
