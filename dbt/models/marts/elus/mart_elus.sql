-- Deputies of the page "Élus": one row per person (see int_elus).
{{ config(materialized='table') }}

select * from {{ ref('int_elus') }}
