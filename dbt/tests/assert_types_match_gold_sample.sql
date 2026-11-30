{{ config(static_analysis='off') }}
-- Regression test: the rule-based type must match the hand-checked sample
-- (data/gold/an_types_scrutin_echantillon.csv). dbt runs from dbt/.
select g.scrutin_uid, g.type_verifie, t.type_scrutin
from read_csv_auto('../data/gold/an_types_scrutin_echantillon.csv') as g
inner join {{ ref('int_an__scrutins_types') }} as t using (scrutin_uid)
where g.type_verifie <> t.type_scrutin
