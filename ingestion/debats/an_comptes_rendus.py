"""Ingest the full reports of the Assemblée nationale's public sittings (comptes rendus).

Downloads the open-data archive of the legislature's sitting reports (one XML file per
sitting, "Syceron" format), keeps it dated in data/raw/an_debats/, and loads four raw
tables into data/warehouse.duckdb:
  - raw_an_cr_seances       : one row per sitting (date, number, state of the report)
  - raw_an_cr_points        : agenda titles (text under discussion, sub-titles)
  - raw_an_cr_interventions : one row per speech paragraph: speaker (PA… id, same as
    AMO20), quality (rapporteur, ministre…), type (code_grammaire), agenda point,
    text without stage directions, stage directions (applause, interruptions…)
  - raw_an_cr_amendements   : amendments discussed, from the sitting's table of contents:
    number, amendment or sub-amendment, and id_syceron of the paragraph where its
    discussion starts (links to raw_an_cr_interventions.id_syceron)

Text is kept as published (Licence Ouverte / Etalab), stage directions are split
out because they are the reporters' words, not the speaker's.

Source: https://data.assemblee-nationale.fr/travaux-parlementaires/debats
Usage:
  python ingestion/debats/an_comptes_rendus.py            # 16th and 17th legislatures
  python ingestion/debats/an_comptes_rendus.py --legislatures 17
  python ingestion/debats/an_comptes_rendus.py --zip path.zip
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime
from pathlib import Path

import duckdb
import pandas as pd
import requests

URL = (
    "https://data.assemblee-nationale.fr/static/openData/repository/{leg}/vp/syceronbrut/"
    "syseron.xml.zip"
)
ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "an_debats"
DB_PATH = ROOT / "data" / "warehouse.duckdb"
USER_AGENT = "paroles-actes/0.1 (+https://github.com/AMin-dSet/paroles-actes)"

NS = "{http://schemas.assemblee-nationale.fr/referentiel}"
SPACES = re.compile(r"[ \t\r\f\v]+")
NEWLINES = re.compile(r"\s*\n\s*")


def tag(el: ET.Element) -> str:
    return el.tag.removeprefix(NS)


def child_text(el: ET.Element | None, name: str) -> str | None:
    if el is None:
        return None
    c = el.find(NS + name)
    return c.text.strip() if c is not None and c.text and c.text.strip() else None


def clean(text: str) -> str | None:
    text = NEWLINES.sub("\n", SPACES.sub(" ", text)).strip()
    return text or None


def split_texte(el: ET.Element | None) -> tuple[str | None, str | None]:
    """<texte> -> (speech without stage directions, stage directions).

    Stage directions are <italique> runs ("(Applaudissements sur les bancs du groupe
    EcoS)"); <br/> is the only line break (newlines in the XML source are spaces).
    """
    if el is None:
        return None, None
    parole: list[str] = []
    didascalies: list[str] = []

    def walk(node: ET.Element, in_italique: bool) -> None:
        name = tag(node)
        target = didascalies if in_italique or name == "italique" else parole
        if name == "br":
            parole.append("\n")
        elif node.text:
            target.append(node.text.replace("\n", " "))
        inside = in_italique or name == "italique"
        for child in node:
            walk(child, inside)
            if child.tail:
                (didascalies if inside else parole).append(child.tail.replace("\n", " "))
        if name == "italique":
            didascalies.append(" | ")

    walk(el, False)
    did = clean("".join(didascalies).replace(" | ", "\n"))
    return clean("".join(parole)), did


def amendements_du_sommaire(uid: str | None, meta: ET.Element | None) -> list[dict]:
    """Amendments listed in the table of contents. Each <lienAdt> carries the
    id_syceron of the paragraph where the amendment's discussion starts."""
    sommaire = meta.find(NS + "sommaire") if meta is not None else None
    if sommaire is None:
        return []
    out = []
    for para in sommaire.iter(NS + "para"):
        liens = para.findall(NS + "lienAdt")
        if not liens:
            continue
        sous = (para.text or "").strip().lower().startswith("sous-amendement")
        for lien in liens:
            # one link can group identical amendments: " 2713, 2714, 2715"
            for numero in re.findall(r"\d+", lien.text or ""):
                out.append(
                    {
                        "compte_rendu_uid": uid,
                        "id_syceron": lien.get("id_syceron"),
                        "numero": numero,
                        "sous_amendement": sous,
                    }
                )
    return out


def parse_seance(xml_bytes: bytes) -> tuple[dict, list[dict], list[dict], list[dict]]:
    root = ET.fromstring(xml_bytes)
    meta = root.find(NS + "metadonnees")
    uid = child_text(root, "uid")
    raw_date = child_text(meta, "dateSeance") or ""
    seance = {
        "compte_rendu_uid": uid,
        "seance_ref": child_text(root, "seanceRef"),
        "session_ref": child_text(root, "sessionRef"),
        "date_seance": datetime.strptime(raw_date[:12], "%Y%m%d%H%M") if raw_date else None,
        "num_seance": child_text(meta, "numSeance"),
        "num_seance_jour": child_text(meta, "numSeanceJour"),
        "legislature": child_text(meta, "legislature"),
        "session": child_text(meta, "session"),
        "etat": child_text(meta, "etat"),
        "version": child_text(meta, "version"),
        "heure_generation": child_text(meta, "heureGeneration"),
    }
    points, interventions = [], []
    amendements = amendements_du_sommaire(uid, meta)
    contenu = root.find(NS + "contenu")
    if contenu is None:
        return seance, points, interventions, amendements
    for el in contenu.iter():
        name = tag(el)
        if name not in ("point", "paragraphe"):
            continue
        a = el.attrib
        texte, didascalies = split_texte(el.find(NS + "texte"))
        if name == "point":
            points.append(
                {
                    "compte_rendu_uid": uid,
                    "ordre_absolu_seance": int(a.get("ordre_absolu_seance", -1)),
                    "valeur_ptsodj": a.get("valeur_ptsodj"),
                    "nivpoint": a.get("nivpoint"),
                    "code_grammaire": a.get("code_grammaire"),
                    "titre": texte,
                    "valeur": (a.get("valeur") or "").strip() or None,
                }
            )
            continue
        orateur = el.find(f"{NS}orateurs/{NS}orateur")
        interventions.append(
            {
                "compte_rendu_uid": uid,
                "ordre_absolu_seance": int(a.get("ordre_absolu_seance", -1)),
                "id_syceron": a.get("id_syceron"),
                "valeur_ptsodj": a.get("valeur_ptsodj"),
                "id_acteur": a.get("id_acteur") or None,
                "id_mandat": a.get("id_mandat") or None,
                "orateur_nom": child_text(orateur, "nom"),
                "orateur_qualite": child_text(orateur, "qualite"),
                "code_grammaire": a.get("code_grammaire"),
                "code_style": a.get("code_style"),
                "texte": texte,
                "didascalies": didascalies,
            }
        )
    return seance, points, interventions, amendements


def download(url: str, dest: Path) -> Path:
    if dest.exists():
        print(f"[skip] {dest.name} déjà téléchargé aujourd'hui")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for essai in range(1, 4):  # the server sometimes cuts long downloads
        print(f"[download] {url} (essai {essai})")
        try:
            with requests.get(
                url, stream=True, timeout=300, headers={"User-Agent": USER_AGENT}
            ) as r:
                r.raise_for_status()
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        f.write(chunk)
            break
        except requests.RequestException as exc:
            print(f"[warn] téléchargement interrompu : {exc}")
            if essai == 3:
                raise
            time.sleep(10 * essai)
    tmp.replace(dest)
    return dest


def load(zip_paths: list[Path], db: Path) -> None:
    seances, points, interventions, amendements = [], [], [], []
    for zip_path in zip_paths:
        with zipfile.ZipFile(zip_path) as z:
            names = [n for n in z.namelist() if n.endswith(".xml")]
            nom = f"{zip_path.parent.name}/{zip_path.name}"
            print(f"[parse] {len(names)} comptes rendus dans {nom}")
            for n in names:
                s, p, i, a = parse_seance(z.read(n))
                seances.append(s)
                points += p
                interventions += i
                amendements += a
    con = duckdb.connect(str(db))
    for table, rows in (
        ("raw_an_cr_seances", seances),
        ("raw_an_cr_points", points),
        ("raw_an_cr_interventions", interventions),
        ("raw_an_cr_amendements", amendements),
    ):
        df = pd.DataFrame(rows)  # noqa: F841 (read by DuckDB below)
        con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM df")
        sources = ", ".join(f"{z.parent.name}/{z.name}" for z in zip_paths)
        con.execute(f"COMMENT ON TABLE {table} IS 'source: {sources}'")
    con.close()
    print(
        f"[ok] {len(seances)} séances, {len(points)} titres, "
        f"{len(interventions)} paragraphes, {len(amendements)} amendements → {db.name}"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--legislatures", default="16,17", help="séparées par des virgules")
    ap.add_argument("--zip", type=Path, help="archive locale (une seule législature)")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()
    legislatures = args.legislatures.split(",")
    if args.zip and len(legislatures) > 1:
        ap.error("--zip ne s'utilise qu'avec une seule législature (--legislatures 17)")
    zips = (
        [args.zip]
        if args.zip
        else [
            download(
                URL.format(leg=leg), RAW_DIR / leg / f"syseron_{date.today():%Y-%m-%d}.xml.zip"
            )
            for leg in legislatures
        ]
    )
    load(zips, args.db)
    return 0


if __name__ == "__main__":
    sys.exit(main())
