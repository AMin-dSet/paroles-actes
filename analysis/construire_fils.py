"""Data of the law threads: one subject followed through time, before and after an event.

Called by construire_site.py. A single file, donnees/fils.js, read by the "Thèmes" page
(under the events of the chronology) and by the "Lois" page (section « Sur le même sujet »).
The texts come from the seeds fils*: written by an AI from the pages they cite, they carry
that mention down to the page (site/fil.js).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import duckdb


def insecables(texte):
    """French quotes and double punctuation never start or end a line on their own."""
    if not isinstance(texte, str) or texte.startswith("http"):
        return texte
    return re.sub(r" (?=[»:;?!%])", "\u00a0", re.sub(r"« ", "«\u00a0", texte))


def construire_fils(
    con: duckdb.DuckDBPyConnection, chemin: Path, ecrire: Callable[[Path, str, object], int]
) -> int:
    """Write donnees/fils.js; gives the number of threads."""

    def lignes(sql: str, fil_id: str) -> list[dict]:
        """Rows as dictionaries, without the empty columns."""
        curseur = con.execute(sql, [fil_id])
        noms = [c[0] for c in curseur.description]
        return [
            {n: insecables(v) for n, v in zip(noms, ligne, strict=True) if v is not None}
            for ligne in curseur.fetchall()
        ]

    fils = [
        {
            "id": fil_id,
            "titre": insecables(titre),
            "chapo": insecables(chapo),
            "avant": avant,
            "moment": moment,
            "limites": insecables(limites),
            "par": par,
            "le": le,
            "relu": statut == "relu",
            "mots": lignes(
                """select mot, definition, source_url as url, source_libelle as source
                   from fils_mots where fil_id = ? order by ordre""",
                fil_id,
            ),
            "etapes": lignes(
                """select date_etape as date, nature, titre, resume, loi_numero as loi,
                          evenement_id as evenement, scrutin_objet as objet, nb_pour as pour,
                          nb_contre as contre, nb_abstentions as abst, date_scrutin as vote,
                          source_url as url, source_libelle as source,
                          source2_url as url2, source2_libelle as source2
                   from mart_fils_etapes where fil_id = ? order by ordre""",
                fil_id,
            ),
            "changements": lignes(
                """select sujet, avant, avant_source_url as avant_url,
                          avant_source_libelle as avant_source, apres, acte, date_acte as date,
                          loi_numero as loi, source_url as url, source_libelle as source,
                          limite, limite_source_url as limite_url,
                          limite_source_libelle as limite_source
                   from fils_changements where fil_id = ? order by ordre""",
                fil_id,
            ),
        }
        for fil_id, titre, chapo, avant, moment, limites, par, le, statut in con.execute(
            """select fil_id, titre, chapo, avant_date, avant_moment, limites, redige_par,
                      redige_le, statut
               from fils order by fil_id"""
        ).fetchall()
    ]
    ecrire(chemin, "fils", fils)
    return len(fils)
