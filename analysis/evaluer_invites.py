"""Evaluate the guest rules (int_youtube__invites) against the hand-checked sample.

The sample (data/gold/youtube_invites_echantillon.csv) has two sets, each drawn
stratified (mentions predicted as speaking / predicted as only cited, media and creator
channels): "mise_au_point" (60 + 60), used to write the rules, and "validation"
(40 + 40), drawn afterwards with the rules frozen. Only "validation" gives honest
figures. Precision is read directly on the first stratum; recall is estimated by
weighting each stratum by its size in the warehouse (a 50/50 sample overstates it).

Two definitions of a positive:
  - parole : the person speaks on the channel (role_verifie = invite or extrait)
  - invite : the channel hosts the person (role_verifie = invite)
"incertain" rows are left out.

Usage:
  python analysis/evaluer_invites.py
"""

from __future__ import annotations

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.duckdb"
GOLD = ROOT / "data" / "gold" / "youtube_invites_echantillon.csv"


def evaluer(con: duckdb.DuckDBPyConnection, positifs: tuple[str, ...], jeu: str) -> dict:
    pos = ", ".join(f"'{p}'" for p in positifs)
    vp, fp, fn, vn = con.execute(
        f"""
        WITH g AS (
            SELECT g.role_verifie, i.invite
            FROM read_csv('{GOLD.as_posix()}', all_varchar = true) AS g
            INNER JOIN int_youtube__invites AS i USING (video_id, personne_id)
            WHERE g.role_verifie <> 'incertain' AND g.jeu = '{jeu}'
        )
        SELECT
            count(*) FILTER (WHERE invite AND role_verifie IN ({pos})),
            count(*) FILTER (WHERE invite AND role_verifie NOT IN ({pos})),
            count(*) FILTER (WHERE NOT invite AND role_verifie IN ({pos})),
            count(*) FILTER (WHERE NOT invite AND role_verifie NOT IN ({pos}))
        FROM g
        """
    ).fetchone()
    n_pos, n_neg = con.execute(
        """
        SELECT count(*) FILTER (WHERE invite), count(*) FILTER (WHERE NOT invite)
        FROM int_youtube__invites AS i
        INNER JOIN chaines_youtube AS s USING (chaine_id)
        WHERE s.type_acteur IN ('media', 'createur')
        """
    ).fetchone()
    precision = vp / (vp + fp) if vp + fp else float("nan")
    taux_manques = fn / (fn + vn) if fn + vn else float("nan")
    # weighted: positives found ≈ precision × n_pos ; missed ≈ miss rate × n_neg
    trouves, manques = precision * n_pos, taux_manques * n_neg
    return {
        "vp": vp, "fp": fp, "fn": fn, "vn": vn,
        "precision": precision,
        "rappel_estime": trouves / (trouves + manques) if trouves + manques else float("nan"),
        "n_pos": n_pos, "n_neg": n_neg,
    }  # fmt: skip


def main() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    for jeu in ("validation", "mise_au_point"):
        print(f"== {jeu}" + (" (rules tuned on it: optimistic)" if jeu == "mise_au_point" else ""))
        for nom, positifs in (("parole (invité ou extrait)", ("invite", "extrait")),
                            ("invité seul", ("invite",))):  # fmt: skip
            r = evaluer(con, positifs, jeu)
            print(
                f"{nom:<28} VP={r['vp']:>3} FP={r['fp']:>3} FN={r['fn']:>3} VN={r['vn']:>3}  "
                f"précision={r['precision']:.2f}  rappel estimé={r['rappel_estime']:.2f}  "
                f"(strates : {r['n_pos']} prédits, {r['n_neg']} non prédits)"
            )
    con.close()


if __name__ == "__main__":
    main()
