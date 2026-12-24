"""Ingest the short summaries of laws written by vie-publique.fr (DILA).

The site refuses automated clients on its pages, but publishes an official RSS feed of
its "Panorama des lois": for each of the last 100 bills, ordinances and laws, a title, a
summary of two or three sentences, a date and an address. Only this feed is read.

The feed goes back about six months. Older summaries come from the copies of the same
feed kept by the Internet Archive (--archives, one copy a month, needed once).

Loads one raw table into data/warehouse.duckdb:
  - raw_lois_resumes : one row per version of a summary, with the first and last time it
    was seen (a bill keeps its number on the site when it becomes a law, and its title
    and summary are then rewritten)

Files kept: every copy of the feed that brought something new, data/raw/lois/resumes/.
The table is made again from all of them.

Source: https://www.vie-publique.fr/lois-feeds.xml ("Panorama des lois")
Licence: Licence Ouverte v2.0 (vie-publique.fr, "Utiliser nos contenus": lois).
Usage:
  python ingestion/lois/resumes_vie_publique.py [--archives]
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd
import requests

FLUX = "https://www.vie-publique.fr/lois-feeds.xml"
ARCHIVES = "https://web.archive.org"
DEBUT_ARCHIVES = "202207"  # the laws studied start in July 2022
ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "lois" / "resumes"
DB_PATH = ROOT / "data" / "warehouse.duckdb"
USER_AGENT = "Mozilla/5.0 (compatible; lecteur-rss/1.0)"
DC = "{http://purl.org/dc/elements/1.1/}"
COLONNES = [
    "texte_id", "titre", "resume", "type_texte", "themes", "url", "date_maj",
    "premiere_vue", "derniere_vue",
]  # fmt: skip


# ---------- feed ----------
def texte(noeud: ET.Element, balise: str) -> str:
    """Text of a field; old copies of the feed escape their entities twice."""
    brut = html.unescape(noeud.findtext(balise) or "")
    return re.sub(r"[ \t\r\n]+", " ", re.sub(r"<[^>]+>", "", brut)).strip()


def parse(xml: bytes) -> list[dict]:
    """Items of the feed. ValueError when the answer is not the feed (error page…)."""
    try:
        items = ET.fromstring(xml).findall("./channel/item")
    except ET.ParseError as e:
        raise ValueError("la réponse n'est pas un flux RSS") from e
    if not items:
        raise ValueError("flux RSS sans aucun texte")
    lignes = []
    for item in items:
        url = texte(item, "link").split("?")[0].replace("http://", "https://")
        numero = re.search(r"/loi/(\d+)", url)
        resume = texte(item, f"{DC}description")
        if not numero or not resume:
            continue
        maj = item.find(f"{DC}date/time")
        lignes.append(
            {
                "texte_id": int(numero[1]),
                # no-break spaces kept in the summary, not in the title, which is compared
                "titre": re.sub(r"\s+", " ", texte(item, "title")),
                "resume": resume,
                "type_texte": texte(item, f"{DC}type") or None,
                "themes": texte(item, f"{DC}subject") or None,
                "url": url,
                "date_maj": maj.get("datetime", "")[:10] or None if maj is not None else None,
            }
        )
    return lignes


def signature(lignes: list[dict]) -> str:
    """Changes when a text is added or rewritten, not each time the feed is generated."""
    contenu = json.dumps(sorted(lignes, key=lambda x: x["texte_id"]), ensure_ascii=False)
    return hashlib.sha256(contenu.encode()).hexdigest()[:16]


def telecharger(url: str) -> bytes:
    r = requests.get(url, timeout=60, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    return r.content


def derniere_version() -> str:
    return signature(parse(telecharger(FLUX)))


# ---------- copies ----------
def quand(copie: Path) -> datetime:
    """'flux_20261224193000.xml.gz' -> 2026-12-24 19:30."""
    return datetime.strptime(copie.name.split("_")[1].split(".")[0], "%Y%m%d%H%M%S")


def copies(dossier: Path) -> list[Path]:
    return sorted(dossier.glob("*_*.xml.gz"), key=quand)


def garder(xml: bytes, chemin: Path) -> None:
    tmp = chemin.with_suffix(".part")
    tmp.write_bytes(gzip.compress(xml, mtime=0))
    tmp.replace(chemin)


def collecter_flux(dossier: Path) -> None:
    """Keep the current feed if it differs from the last copy."""
    xml = telecharger(FLUX)
    derniere = [c for c in copies(dossier) if c.name.startswith("flux_")][-1:]
    if derniere and signature(parse(gzip.decompress(derniere[0].read_bytes()))) == signature(
        parse(xml)
    ):
        return
    garder(xml, dossier / f"flux_{datetime.now():%Y%m%d%H%M%S}.xml.gz")


def collecter_archives(dossier: Path, pause: float = 1.5) -> None:
    """Copies of the feed kept by the Internet Archive that are not here yet."""
    r = requests.get(
        f"{ARCHIVES}/cdx/search/cdx",
        params={
            "url": FLUX,
            "from": DEBUT_ARCHIVES,
            "fl": "timestamp,original",
            "filter": ["statuscode:200", "mimetype:application/rss.xml"],
            "collapse": "timestamp:6",  # the first copy of each month
        },
        timeout=60,
        headers={"User-Agent": USER_AGENT},
    )
    r.raise_for_status()
    for ligne in r.text.splitlines():
        horodatage, url = ligne.split()
        chemin = dossier / f"archive_{horodatage}.xml.gz"
        if chemin.exists():
            continue
        try:
            xml = telecharger(f"{ARCHIVES}/web/{horodatage}id_/{url}")
            parse(xml)
        except (requests.RequestException, ValueError) as e:
            print(f"[archive] {horodatage} : {e} ; à relancer plus tard")
            continue
        garder(xml, chemin)
        print(f"[archive] {horodatage}")
        time.sleep(pause)


def versions(dossier: Path) -> list[dict]:
    """Every version of every summary, from the oldest copy to the latest."""
    vues: dict[tuple, dict] = {}
    for copie in copies(dossier):
        instant = quand(copie)
        for x in parse(gzip.decompress(copie.read_bytes())):
            cle = (x["texte_id"], x["titre"], x["resume"])
            premiere = vues[cle]["premiere_vue"] if cle in vues else instant
            vues[cle] = {**x, "premiere_vue": premiere, "derniere_vue": instant}
    return list(vues.values())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--archives",
        action="store_true",
        help="lire aussi les copies anciennes du flux (Internet Archive)",
    )
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    collecter_flux(RAW_DIR)
    if args.archives:
        collecter_archives(RAW_DIR)
    df = pd.DataFrame(versions(RAW_DIR), columns=COLONNES)
    con = duckdb.connect(str(args.db))
    con.execute("CREATE OR REPLACE TABLE raw_lois_resumes AS SELECT * FROM df")
    con.close()
    print(
        f"[ok] {df['texte_id'].nunique()} textes résumés ({len(df)} versions, "
        f"{len(copies(RAW_DIR))} copies du flux) → {args.db.name}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
