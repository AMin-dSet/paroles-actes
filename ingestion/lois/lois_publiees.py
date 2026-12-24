"""Ingest the laws published in the Journal officiel, from two DILA open-data sets.

  - DOLE, the legislative files of Légifrance: every law with its official title, the
    statement of reasons of the bill (exposé des motifs) and links to the files of both
    chambers. A new law enters it a day or more after its publication.
  - JORF, the Journal officiel itself: read for the last days only, so that a law is
    known the day it is published. The text gives its number, dates, signatories and
    "travaux préparatoires" (bills, reports, readings).

Loads two raw tables into data/warehouse.duckdb:
  - raw_lois_dole : one row per DOLE file (enacted laws and bills)
  - raw_lois_jo   : one row per law read in the Journal officiel

Files kept: the DOLE archives in data/raw/lois/dole/; from the JORF archives (several
MB a day, mostly decrees), only the laws, one XML file each in data/raw/lois/jo/, and
the list of the archives already read. Approval of international agreements is in the
JORF but not in DOLE.

Source: https://echanges.dila.gouv.fr/OPENDATA/ (DOLE, JORF)
Licence: Licence Ouverte v2.0 (DILA).
Usage:
  python ingestion/lois/lois_publiees.py [--jours 10]
"""

from __future__ import annotations

import argparse
import html
import io
import json
import re
import sys
import tarfile
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb
import pandas as pd
import requests

BASE = "https://echanges.dila.gouv.fr/OPENDATA"
ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "lois"
DB_PATH = ROOT / "data" / "warehouse.duckdb"
USER_AGENT = "paroles-actes/0.1 (+https://github.com/AMin-dSet/paroles-actes)"
ARCHIVE = re.compile(
    r'href="((?:Freemium_)?(?:dole|jorf)(?:_global)?_(\d{8})-(\d{6})\.tar\.gz)"', re.I
)


# ---------- archives ----------
def lister(jeu: str, page: str | None = None) -> list[tuple[str, str]]:
    """(timestamp, name) of the archives of a set, oldest first."""
    if page is None:
        r = requests.get(f"{BASE}/{jeu}/", timeout=60, headers={"User-Agent": USER_AGENT})
        r.raise_for_status()
        page = r.text
    return sorted({(m[2] + m[3], m[1]) for m in ARCHIVE.finditer(page)})


def a_garder(archives: list[tuple[str, str]]) -> list[str]:
    """The latest full archive and the daily ones that follow it."""
    complets = [a for a in archives if a[1].lower().startswith("freemium")]
    if not complets:
        raise ValueError("aucune archive complète dans la liste")
    return [nom for quand, nom in archives if quand >= complets[-1][0]]


def derniere_archive() -> str:
    """Names of the latest archives of both sets: changes when something is published."""
    return " ".join(lister(jeu)[-1][1] for jeu in ("DOLE", "JORF"))


def telecharger(jeu: str, nom: str) -> bytes:
    r = requests.get(f"{BASE}/{jeu}/{nom}", timeout=300, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    return r.content


def fichiers_xml(archive: Path | bytes, morceau: str = "") -> Iterator[bytes]:
    """XML files of a tar.gz whose path contains `morceau`."""
    source = {"fileobj": io.BytesIO(archive)} if isinstance(archive, bytes) else {"name": archive}
    with tarfile.open(mode="r:gz", **source) as t:
        for membre in t:
            if membre.isfile() and membre.name.endswith(".xml") and morceau in membre.name:
                yield t.extractfile(membre).read()


# ---------- text ----------
def paragraphes(noeud: ET.Element | None) -> list[str]:
    """Plain text of an XHTML fragment, one string per block."""
    if noeud is None:
        return []
    brut = ET.tostring(noeud, encoding="unicode")
    brut = re.sub(r"<(?:br|/p|/div|/li|/h\d|/tr)\b[^>]*>", "\n", brut)
    texte = html.unescape(re.sub(r"<[^>]+>", "", brut))
    lignes = (re.sub(r"\s+", " ", x).strip() for x in texte.split("\n"))
    return [x for x in lignes if x]


def valeur(racine: ET.Element, chemin: str) -> str | None:
    texte = racine.findtext(f".//{chemin}")
    return re.sub(r"\s+", " ", texte).strip() or None if texte else None


MOIS = (
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
)
DATE = re.compile(rf"\b(\d{{1,2}})(?:er)? ({'|'.join(MOIS)}) (\d{{4}})", re.I)


def date_fr(texte: str) -> str | None:
    """Last date written in a French text: '… et adoption le 1er mars 2026' -> '2026-03-01'."""
    dates = DATE.findall(texte)
    if not dates:
        return None
    j, m, a = dates[-1]
    return f"{a}-{MOIS.index(m.lower()) + 1:02d}-{int(j):02d}"


def lire_travaux(lignes: list[str]) -> dict:
    """Readings of a law from its "travaux préparatoires".

    textes_an: numbers of the bills, reports and adopted texts ("TA") at the Assemblée,
    as in its own references (B2892, BTA0352); lectures: dated adoptions and decision of
    the Conseil constitutionnel, in order.
    """
    chambre, textes_an, lectures = None, [], []
    for ligne in lignes:
        if m := re.match(r"(Assemblée nationale|Sénat|Conseil constitutionnel)\b", ligne):
            chambre = m[1]
        if chambre == "Assemblée nationale":
            ta = re.findall(r"\(TA n° ?(\d+)", ligne)
            textes_an += [f"BTA{int(n):04d}" for n in ta]
            if not ta:
                textes_an += [f"B{int(n):04d}" for n in re.findall(r"n° ?(\d+)\)? ?[;.]?$", ligne)]
        if chambre == "Conseil constitutionnel":
            if "DC" in ligne and (d := date_fr(ligne)):
                lectures.append({"chambre": chambre, "date": d})
        elif re.search(r"\badoption\b", ligne) and (d := date_fr(ligne)):
            lectures.append({"chambre": chambre, "date": d})
    return {"textes_an": textes_an, "lectures": json.dumps(lectures, ensure_ascii=False)}


# ---------- DOLE ----------
def liens(noeud: ET.Element | None, rubrique: str = "") -> Iterator[dict]:
    """Links of a DOLE file with the headings above them."""
    for enfant in noeud if noeud is not None else []:
        if enfant.tag == "LIEN":
            yield {
                "rubrique": rubrique,
                "libelle": enfant.get("libelle"),
                "url": enfant.get("lien"),
            }
        elif enfant.tag == "NIVEAU":
            titre = enfant.get("libelle") or ""
            yield from liens(enfant, f"{rubrique} > {titre}" if rubrique else titre)


def numero_et_date(titre: str) -> tuple[str | None, str | None]:
    """'LOI n° 2026-1185 du 16 décembre 2026 visant…' -> ('2026-1185', '2026-12-16')."""
    m = re.match(r"LOI\b.{0,20}?n° ?(\d{4}-\d+) du (\d{1,2}(?:er)? \S+ \d{4})", titre, re.I)
    return (m[1], date_fr(m[2])) if m else (None, None)


def parse_dole(xml: bytes) -> dict:
    r = ET.fromstring(xml)
    titre = valeur(r, "TITRE") or ""
    numero, date_loi = numero_et_date(titre)
    return {
        "dole_id": valeur(r, "ID"),
        "jo_id": valeur(r, "ID_TEXTE_1"),
        "type": valeur(r, "TYPE"),
        "numero": numero,
        "date_loi": date_loi,
        "titre": titre,
        "legislature": int(valeur(r, "LEGISLATURE/NUMERO") or 0) or None,
        "expose_motifs": paragraphes(r.find(".//EXPOSE_MOTIF")),
        "liens": json.dumps(list(liens(r.find(".//ARBORESCENCE"))), ensure_ascii=False),
    }


def charger_dole() -> pd.DataFrame:
    dossier = RAW_DIR / "dole"
    dossier.mkdir(parents=True, exist_ok=True)
    noms = a_garder(lister("DOLE"))
    for nom in noms:
        if not (dossier / nom).exists():
            print(f"[download] {nom}")
            tmp = dossier / f"{nom}.part"
            tmp.write_bytes(telecharger("DOLE", nom))
            tmp.replace(dossier / nom)
    dossiers = {}  # a file updated by a daily archive replaces the older version
    for nom in noms:
        for xml in fichiers_xml(dossier / nom):
            d = parse_dole(xml)
            dossiers[d["dole_id"]] = d
    for ancien in dossier.glob("*.tar.gz"):  # superseded by a newer full archive
        if ancien.name not in noms:
            ancien.unlink()
    return pd.DataFrame(dossiers.values())


# ---------- Journal officiel ----------
def travaux_preparatoires(racine: ET.Element) -> list[str]:
    """The note on the readings; for some laws it is not in its own field but at the end
    of the text."""
    if lignes := paragraphes(racine.find("TP")):
        return lignes
    lignes = paragraphes(racine)
    debuts = [i for i, x in enumerate(lignes) if "Travaux préparatoires" in x]
    return lignes[debuts[-1] :] if debuts else []


def parse_jo(xml: bytes) -> dict | None:
    """A law of the Journal officiel; None for any other text or a correction."""
    r = ET.fromstring(xml)
    titre = valeur(r, "TITREFULL") or ""
    if valeur(r, "NATURE") != "LOI" or titre.endswith("(rectificatif)"):
        return None
    return {
        "jo_id": valeur(r, "ID"),
        "numero": valeur(r, "NUM"),
        "nor": valeur(r, "NOR"),
        "titre": re.sub(r"\s*\(1\)$", "", titre),
        "date_loi": valeur(r, "DATE_TEXTE"),
        "date_publication": valeur(r, "DATE_PUBLI"),
        "url": valeur(r, "ID_ELI_ALIAS") or valeur(r, "ID_ELI"),
        **lire_travaux(travaux_preparatoires(r)),
    }


def charger_jo(jours: int) -> pd.DataFrame:
    dossier = RAW_DIR / "jo"
    dossier.mkdir(parents=True, exist_ok=True)
    fait = dossier / "archives_lues.txt"
    lues = set(fait.read_text(encoding="utf-8").split()) if fait.exists() else set()
    debut = f"{date.today() - timedelta(days=jours):%Y%m%d}"
    for quand, nom in lister("JORF"):
        if quand < debut or nom in lues or nom.lower().startswith("freemium"):
            continue
        n = 0
        for xml in fichiers_xml(telecharger("JORF", nom), "/texte/version/"):
            if b"<NATURE>LOI</NATURE>" in xml and (loi := parse_jo(xml)):
                (dossier / f"{loi['jo_id']}.xml").write_bytes(xml)
                n += 1
        with open(fait, "a", encoding="utf-8") as f:
            f.write(nom + "\n")
        print(f"[jo] {nom} : {n} lois")
    return pd.DataFrame(
        [loi for f in sorted(dossier.glob("*.xml")) if (loi := parse_jo(f.read_bytes()))],
        columns=[
            "jo_id", "numero", "nor", "titre", "date_loi", "date_publication", "url",
            "textes_an", "lectures",
        ],
    )  # fmt: skip


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jours", type=int, default=10, help="Journaux officiels à lire, en jours")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()
    debut = datetime.now()
    df_dole, df_jo = charger_dole(), charger_jo(args.jours)
    con = duckdb.connect(str(args.db))
    con.execute("CREATE OR REPLACE TABLE raw_lois_dole AS SELECT * FROM df_dole")
    con.execute(
        "CREATE OR REPLACE TABLE raw_lois_jo AS SELECT * REPLACE "
        "(CAST(textes_an AS VARCHAR[]) AS textes_an) FROM df_jo"
    )
    con.close()
    n = (df_dole["type"] == "LOI_PUBLIEE").sum()
    duree = (datetime.now() - debut).total_seconds()
    print(f"[ok] {n} lois dans DOLE, {len(df_jo)} lues au JO en {duree:.0f} s → {args.db.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
