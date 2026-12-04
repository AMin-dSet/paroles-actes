"""Ingest the metadata of the "discours publics" collection (vie-publique.fr, DILA).

Downloads vp_discours.json (full, non-incremental file, updated daily), keeps it
dated in data/raw/dila/, and loads two raw tables into data/warehouse.duckdb:
Key: discours_id is the vie-publique.fr page number taken from the URL (always present
and unique); the DILA "id" field is kept as id_dila but can be missing (211 documents)
or shared by two documents (104 ids).

  - raw_dila_discours     : one row per speech, interview, press conference or
    communiqué (title, date, type, issuer, media, themes, descriptors, URL)
  - raw_dila_intervenants : one row per speaker of a document (name, quality)

Metadata only: the texts are on vie-publique.fr, which refuses automated clients
(bot-mitigation cookie and JavaScript redirect, checked on 2026-12-04); they are
not fetched. Since April 2022 the collection only covers the executive (President,
government, Prime Minister): political parties and unions are no longer followed.

Source: https://www.data.gouv.fr/datasets/metadonnees-des-discours-publics-de-vie-publique-fr
Licence: Licence Ouverte v2.0 — cite DILA, the download URL, the file name and date.
Usage:
  python ingestion/discours/dila_discours.py
  python ingestion/discours/dila_discours.py --json path.json
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import duckdb
import requests

URL = "https://echanges.dila.gouv.fr/OPENDATA/DISCOURS_PUBLICS/vp_discours.json"
ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "dila"
DB_PATH = ROOT / "data" / "warehouse.duckdb"
USER_AGENT = "paroles-actes/0.1 (+https://github.com/AMin-dSet/paroles-actes)"


def download(dest: Path) -> Path:
    if dest.exists():
        print(f"[skip] {dest.name} déjà téléchargé aujourd'hui")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"[download] {URL}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(URL, stream=True, timeout=300, headers={"User-Agent": USER_AGENT}) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    tmp.replace(dest)
    return dest


def load(json_path: Path, db: Path) -> None:
    src = json_path.as_posix()
    con = duckdb.connect(str(db))
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_dila_discours AS
        SELECT
            regexp_extract(url, '/discours/(\\d+)-', 1) AS discours_id,
            id AS id_dila,
            trim(regexp_replace(titre, '\\s+', ' ', 'g')) AS titre,
            url,
            domaine,
            try_cast(prononciation AS date) AS date_prononciation,
            auteur_moral,
            nullif(trim(circonstance), '') AS circonstance,
            type_emetteur,
            type_document,
            type_media,
            media,
            resume,
            thematiques,
            descripteurs,
            try_cast(mise_en_ligne AS date) AS date_mise_en_ligne,
            try_cast(mise_a_jour AS date) AS date_mise_a_jour,
            '{json_path.name}' AS fichier_source
        FROM read_json('{src}', maximum_object_size = 400000000)
        """
    )
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_dila_intervenants AS
        SELECT
            regexp_extract(d.url, '/discours/(\\d+)-', 1) AS discours_id,
            i.rang AS rang,
            nullif(trim(i.v.nom), '') AS nom,
            nullif(trim(i.v.qualite), '') AS qualite,
            nullif(trim(i.v.qualite_long), '') AS qualite_long
        FROM read_json('{src}', maximum_object_size = 400000000) AS d,
            unnest(d.intervenants) WITH ORDINALITY AS i(v, rang)
        """
    )
    n_d, n_i = con.execute(
        "SELECT (SELECT count(*) FROM raw_dila_discours), "
        "(SELECT count(*) FROM raw_dila_intervenants)"
    ).fetchone()
    con.close()
    print(f"[ok] {n_d} documents, {n_i} intervenants → {db.name}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, help="fichier local au lieu du téléchargement")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()
    path = args.json or download(RAW_DIR / f"vp_discours_{date.today():%Y-%m-%d}.json")
    load(path, args.db)
    return 0


if __name__ == "__main__":
    sys.exit(main())
