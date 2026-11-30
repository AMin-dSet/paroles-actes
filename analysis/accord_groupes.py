"""Prototype (QW1): group cohesion and inter-group agreement at the Assemblée nationale.

To be ported to dbt marts (mart_vote_cohesion_groupe). Kept as a quick check.

For each roll call and each group, take the majority position among the group's
members who voted (pour / contre / abstention). Then compute:
  - group cohesion: share of voting members aligned with the majority position
    (NOT the Rice index |pour - contre| / (pour + contre); see PROJECT.md)
  - pairwise agreement: share of common roll calls where two groups' majority
    positions coincide

Limits: a vote is not a position; amendment roll calls weigh as much as final
votes. Use --ensemble to keep only votes on a whole text (title-based heuristic).

Usage:
  python analysis/accord_groupes.py
  python analysis/accord_groupes.py --min-membres 5 --ensemble
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.duckdb"
OUT_DIR = ROOT / "data" / "out"


def has_table(con, name: str) -> bool:
    return bool(
        con.execute(
            "SELECT count(*) FROM information_schema.tables WHERE table_name = ?", [name]
        ).fetchone()[0]
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DB_PATH)
    ap.add_argument(
        "--min-membres",
        type=int,
        default=3,
        help="nb minimal de votants d'un groupe pour qu'il compte sur un scrutin",
    )
    ap.add_argument(
        "--min-scrutins",
        type=int,
        default=50,
        help="nb minimal de scrutins communs pour afficher un accord",
    )
    ap.add_argument(
        "--ensemble",
        action="store_true",
        help="ne garder que les scrutins sur l'ensemble d'un texte",
    )
    args = ap.parse_args()

    con = duckdb.connect(str(args.db), read_only=True)

    # Titles of final votes read "l'ensemble du projet / de la proposition de loi ..."
    clause_ensemble = "AND s.titre ILIKE 'l''ensemble%'" if args.ensemble else ""
    scope = f"""
        SELECT v.*
        FROM raw_an_votes v
        JOIN raw_an_scrutins s USING (scrutin_uid)
        WHERE v.position IN ('pour', 'contre', 'abstention')
        {clause_ensemble}
    """

    con.execute(f"""
        CREATE TEMP TABLE positions AS
        WITH counts AS (
            SELECT scrutin_uid, groupe_ref, position, count(*) AS n
            FROM ({scope})
            GROUP BY ALL
        ),
        ranked AS (
            SELECT *,
                   sum(n) OVER (PARTITION BY scrutin_uid, groupe_ref) AS total,
                   row_number() OVER (PARTITION BY scrutin_uid, groupe_ref ORDER BY n DESC) AS rang,
                   lead(n) OVER (PARTITION BY scrutin_uid, groupe_ref ORDER BY n DESC) AS n_suivant
            FROM counts
        )
        SELECT scrutin_uid, groupe_ref, position AS position_majoritaire,
               n::DOUBLE / total AS cohesion, total
        FROM ranked
        WHERE rang = 1
          AND total >= {int(args.min_membres)}
          AND (n_suivant IS NULL OR n > n_suivant)   -- drop ties
    """)

    if has_table(con, "raw_an_organes"):
        labels = (
            "SELECT organe_ref, coalesce(libelle_abrege, libelle, organe_ref) AS label "
            "FROM raw_an_organes"
        )
    else:
        labels = "SELECT NULL AS organe_ref, NULL AS label WHERE false"
    con.execute(f"CREATE TEMP TABLE labels AS {labels}")

    cohesion = con.execute("""
        SELECT coalesce(l.label, p.groupe_ref) AS groupe,
               count(*) AS nb_scrutins,
               round(avg(cohesion), 3) AS cohesion_moyenne
        FROM positions p LEFT JOIN labels l ON l.organe_ref = p.groupe_ref
        GROUP BY ALL ORDER BY cohesion_moyenne DESC
    """).df()

    accord = con.execute(f"""
        SELECT coalesce(la.label, a.groupe_ref) AS groupe_a,
               coalesce(lb.label, b.groupe_ref) AS groupe_b,
               count(*) AS scrutins_communs,
               round(avg((a.position_majoritaire = b.position_majoritaire)::INT), 3) AS taux_accord
        FROM positions a
        JOIN positions b ON a.scrutin_uid = b.scrutin_uid AND a.groupe_ref < b.groupe_ref
        LEFT JOIN labels la ON la.organe_ref = a.groupe_ref
        LEFT JOIN labels lb ON lb.organe_ref = b.groupe_ref
        GROUP BY ALL
        HAVING count(*) >= {int(args.min_scrutins)}
    """).df()
    con.close()

    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 50)
    print("\n== Cohésion des groupes ==")
    print(cohesion.to_string(index=False))

    if accord.empty:
        print("\nAucune paire de groupes avec assez de scrutins communs.")
        return 0

    # symmetric matrix
    sym = pd.concat(
        [
            accord[["groupe_a", "groupe_b", "taux_accord"]],
            accord.rename(columns={"groupe_a": "groupe_b", "groupe_b": "groupe_a"})[
                ["groupe_a", "groupe_b", "taux_accord"]
            ],
        ]
    )
    matrice = sym.pivot(index="groupe_a", columns="groupe_b", values="taux_accord")
    print("\n== Taux d'accord entre groupes (positions majoritaires) ==")
    print(matrice.round(2).to_string())

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cohesion.to_csv(OUT_DIR / "cohesion_groupes.csv", index=False)
    accord.to_csv(OUT_DIR / "accord_groupes.csv", index=False)
    matrice.to_csv(OUT_DIR / "matrice_accord_groupes.csv")
    print(f"\n[ok] CSV écrits dans {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
