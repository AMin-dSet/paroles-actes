-- Parliamentary groups with a display label that tells successive groups
-- sharing the same short name apart (e.g. UDR 2024-2025 vs UDR since 2025).
select
    groupe_ref,
    libelle,
    libelle_abrege,
    date_debut,
    date_fin,
    case
        when count(*) over (partition by libelle_abrege) > 1 or date_fin is not null
            then libelle_abrege || ' ('
                || strftime(date_debut, '%Y-%m') || ' → '
                || coalesce(strftime(date_fin, '%Y-%m'), '') || ')'
        else libelle_abrege
    end as groupe_label
from {{ ref('stg_an__groupes') }}
