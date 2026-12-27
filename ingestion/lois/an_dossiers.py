"""Ingest the legislative files (dossiers législatifs) of the Assemblée nationale.

Downloads the open-data archive of each legislature and loads three raw tables into
data/warehouse.duckdb:
  - raw_an_dossiers       : one row per file: title, web path, Senate link, procedure
    (projet or proposition de loi), first signatories; for an enacted law, its number,
    title, date and Journal officiel references
  - raw_an_dossiers_actes : one row per step (acte législatif), in order: code, label,
    date, chamber or committee, outcome, roll calls and texts of the step
  - raw_an_propositions   : one row per bill or resolution tabled by deputies (proposition
    de loi, de résolution): its file, short title, date, authors and cosignatories

Source: https://data.assemblee-nationale.fr/travaux-parlementaires/dossiers-legislatifs
Licence: Licence Ouverte / Open Licence (Etalab).
Usage:
  python ingestion/lois/an_dossiers.py           # 16th and 17th legislatures
  python ingestion/lois/an_dossiers.py --force   # download again
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "votes"))
from an_scrutins import DB_PATH, RAW_DIR, as_list, download  # noqa: E402

URL = (
    "https://data.assemblee-nationale.fr/static/openData/repository/{leg}/loi/"
    "dossiers_legislatifs/Dossiers_Legislatifs.json.zip"
)
TYPES_PROPOSITIONS = {"PION", "PNRE"}  # proposition de loi, proposition de résolution


def fichier(leg: int) -> Path:
    return RAW_DIR / f"Dossiers_{leg}.json.zip"


def jour(texte: str | None) -> str | None:
    """'2026-10-12T00:00:00.000+02:00' or '2023-12-01+01:00' -> '2026-10-12'."""
    return texte[:10] if texte else None


def actes(noeud: dict | None, profondeur: int = 0) -> Iterator[tuple[int, dict]]:
    """Steps of a file, depth first, in the order of the source."""
    for acte in as_list((noeud or {}).get("acteLegislatif")):
        yield profondeur, acte
        yield from actes(acte.get("actesLegislatifs"), profondeur + 1)


def textes(acte: dict) -> list[str]:
    """Texts of a step: the bill, the report, the adopted text ('texte adopté')."""
    refs = [acte.get("texteAssocie"), acte.get("texteAdopte")]
    for t in as_list((acte.get("textesAssocies") or {}).get("texteAssocie")):
        refs.append(t.get("refTexteAssocie"))
    return [r for r in refs if isinstance(r, str)]


def parse_dossier(payload: dict) -> tuple[dict, list[dict]]:
    d = payload["dossierParlementaire"]
    titre = d.get("titreDossier") or {}
    initiateurs = as_list(((d.get("initiateur") or {}).get("acteurs") or {}).get("acteur"))
    dossier = {
        "dossier_uid": d["uid"],
        "legislature": int(d["legislature"]),
        "titre": titre.get("titre"),
        "chemin": titre.get("titreChemin"),
        "senat_url": titre.get("senatChemin"),
        "procedure": (d.get("procedureParlementaire") or {}).get("libelle"),
        "initiateurs": [a["acteurRef"] for a in initiateurs if a.get("acteurRef")],
        "loi_numero": None,
        "loi_titre": None,
        "loi_date": None,
        "jo_date": None,
        "loi_nor": None,
    }
    lignes = []
    for ordre, (profondeur, a) in enumerate(actes(d.get("actesLegislatifs"))):
        votes = a.get("voteRefs") if isinstance(a.get("voteRefs"), dict) else {}
        if a.get("codeActe") == "PROM-PUB":
            jo = a.get("infoJO") or {}
            dossier |= {
                "loi_numero": a.get("codeLoi"),
                "loi_titre": a.get("titreLoi"),
                "loi_date": jour(a.get("dateActe")),
                "jo_date": jour(jo.get("dateJO")),
                "loi_nor": jo.get("referenceNOR"),
            }
        lignes.append(
            {
                "dossier_uid": d["uid"],
                "ordre": ordre,
                "profondeur": profondeur,
                "code_acte": a.get("codeActe"),
                "libelle": (a.get("libelleActe") or {}).get("nomCanonique"),
                "date_acte": jour(a.get("dateActe")),
                "organe_ref": a.get("organeRef"),
                "statut": (a.get("statutConclusion") or {}).get("libelle"),
                "scrutins": [v for v in as_list(votes.get("voteRef")) if v],
                "textes": textes(a),
            }
        )
    return dossier, lignes


def signataires(groupe: dict | None, cle: str) -> list[str]:
    """People who signed, without those who took their signature back."""
    return [
        x["acteur"]["acteurRef"]
        for x in as_list((groupe or {}).get(cle))
        if (x.get("acteur") or {}).get("acteurRef")
        and not isinstance(x.get("dateRetraitCosignature"), str)
    ]


def parse_proposition(payload: dict) -> dict | None:
    """A text as its authors tabled it at the Assemblée; None for any other document."""
    d = payload.get("document") or {}
    classe = d.get("classification") or {}
    depot = ((classe.get("famille") or {}).get("depot") or {}).get("code")
    type_ = (classe.get("type") or {}).get("code")
    # INITDEP: first tabled, and not a text back once voted ("Séance") or coming from the
    # other chamber (INITNAV). The Senate's own texts have SN in their identifier.
    if type_ not in TYPES_PROPOSITIONS or depot != "INITDEP":
        return None
    if d.get("provenance") != "Texte Déposé" or not d["uid"].startswith(f"{type_}AN"):
        return None
    titres = d.get("titres") or {}
    chrono = (d.get("cycleDeVie") or {}).get("chrono") or {}
    return {
        "texte_uid": d["uid"],
        "dossier_uid": d.get("dossierRef"),
        "legislature": int(d["legislature"]),
        "type": type_,
        "sous_type": (classe.get("sousType") or {}).get("code"),
        "titre": titres.get("titrePrincipalCourt") or titres.get("titrePrincipal"),
        "date_depot": jour(chrono.get("dateDepot")),
        "auteurs": signataires(d.get("auteurs"), "auteur"),
        "cosignataires": signataires(d.get("coSignataires"), "coSignataire"),
    }


def load(zips: list[Path], db: Path) -> None:
    dossiers, lignes, propositions = [], [], []
    for zip_path in zips:
        with zipfile.ZipFile(zip_path) as z:
            noms = [n for n in z.namelist() if "dossierParlementaire/" in n]
            print(f"[parse] {len(noms)} dossiers dans {zip_path.name}")
            for n in noms:
                d, a = parse_dossier(json.loads(z.read(n)))
                dossiers.append(d)
                lignes += a
            for n in (n for n in z.namelist() if "/document/" in n):
                if p := parse_proposition(json.loads(z.read(n))):
                    propositions.append(p)
    # a file reopened in the next legislature is in both archives: the latest wins
    df_dossiers = pd.DataFrame(dossiers).drop_duplicates("dossier_uid", keep="last")
    df_actes = pd.DataFrame(lignes).drop_duplicates(["dossier_uid", "ordre"], keep="last")
    df_propositions = pd.DataFrame(propositions).drop_duplicates("texte_uid", keep="last")
    con = duckdb.connect(str(db))
    con.execute("CREATE OR REPLACE TABLE raw_an_dossiers AS SELECT * FROM df_dossiers")
    con.execute("CREATE OR REPLACE TABLE raw_an_dossiers_actes AS SELECT * FROM df_actes")
    con.execute("CREATE OR REPLACE TABLE raw_an_propositions AS SELECT * FROM df_propositions")
    con.close()
    n_lois = df_dossiers["loi_numero"].notna().sum()
    print(
        f"[ok] {len(df_dossiers)} dossiers dont {n_lois} lois, {len(df_actes)} étapes, "
        f"{len(df_propositions)} propositions de députés → {db.name}"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--legislatures", default="16,17", help="séparées par des virgules")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()
    legs = [int(x) for x in args.legislatures.split(",")]
    load([download(URL.format(leg=leg), fichier(leg), args.force) for leg in legs], args.db)
    return 0


if __name__ == "__main__":
    sys.exit(main())
