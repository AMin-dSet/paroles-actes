-- Rice is in [0, 1]; the majority share is in [1/3, 1].
select *
from {{ ref('int_an__positions_groupe') }}
where rice < 0 or rice > 1 or part_alignee < 1.0 / 3 or part_alignee > 1
