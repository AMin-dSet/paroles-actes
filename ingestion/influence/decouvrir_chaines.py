"""List candidate YouTube channels from Wikidata (CC0), checked with the YouTube API.

Wikidata gives the YouTube channel id (P2397) of people and organisations. This script
asks for three groups:
  - personnalite : living people with a French Parliament (P4123 Assemblée nationale,
    P1808 Sénat) or European Parliament id (P1186, French citizens only)
  - parti        : French political parties
  - media        : French radio stations, TV channels, newspapers and magazines
then reads each channel's public statistics (channels.list: 1 quota unit per 50 channels)
and writes data/out/chaines_candidates.csv, sorted by group and subscribers, with:
  deja_suivie (already in dbt/seeds/chaines_youtube.csv), personne_id (matched on the
  Assemblée id, else on the normalised full name in int_personnes), and the channel's
  state (introuvable = deleted or wrong id in Wikidata).

The seed is never modified: choosing channels stays a written, manual decision
(docs/methodologie/corpus/chaines_youtube.md).

Usage:
  python ingestion/influence/decouvrir_chaines.py
"""

from __future__ import annotations

import csv
import sys
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from youtube import SEED, Client, get_key  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "warehouse.duckdb"
OUT = ROOT / "data" / "out" / "chaines_candidates.csv"

WDQS = "https://query.wikidata.org/sparql"
USER_AGENT = "paroles-actes/0.1 (+https://github.com/AMin-dSet/paroles-actes)"

REQUETES = {
    "personnalite": """
SELECT DISTINCT ?item ?itemLabel ?yt ?an WHERE {
  ?item wdt:P31 wd:Q5; wdt:P2397 ?yt.
  { ?item wdt:P4123 ?an. } UNION { ?item wdt:P1808 []. }
  UNION { ?item wdt:P1186 []; wdt:P27 wd:Q142. }
  FILTER NOT EXISTS { ?item wdt:P570 []. }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}""",
    "parti": """
SELECT DISTINCT ?item ?itemLabel ?yt WHERE {
  ?item wdt:P31/wdt:P279* wd:Q7278; wdt:P17 wd:Q142; wdt:P2397 ?yt.
  FILTER NOT EXISTS { ?item wdt:P576 []. }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}""",
    "media": """
SELECT DISTINCT ?item ?itemLabel ?yt ?classeLabel WHERE {
  VALUES ?classe { wd:Q14350 wd:Q2001305 wd:Q11032 wd:Q41298 }
  ?item wdt:P31/wdt:P279* ?classe; wdt:P2397 ?yt.
  { ?item wdt:P17 wd:Q142. } UNION { ?item wdt:P495 wd:Q142. }
  FILTER NOT EXISTS { ?item wdt:P576 []. }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}""",
}


def normaliser(nom: str) -> str:
    """Same idea as the dbt macro normaliser_texte: lower case, no accents, single spaces."""
    sans_accents = "".join(
        c for c in unicodedata.normalize("NFD", nom) if unicodedata.category(c) != "Mn"
    )
    return " ".join(sans_accents.lower().replace("’", "'").replace("-", " ").split())


def wikidata(requete: str) -> list[dict]:
    resp = requests.get(
        WDQS,
        params={"query": requete},
        headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"},
        timeout=180,
    )
    resp.raise_for_status()
    return [
        {k: v["value"].rsplit("/", 1)[-1] if k == "item" else v["value"] for k, v in b.items()}
        for b in resp.json()["results"]["bindings"]
    ]


def personnes() -> tuple[dict[str, str], dict[str, str]]:
    """int_personnes: Assemblée number -> personne_id, normalised name -> personne_id."""
    if not DB_PATH.exists():
        return {}, {}
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        rows = con.execute("SELECT personne_id, nom_complet FROM int_personnes").fetchall()
    except duckdb.CatalogException:
        rows = []
    con.close()
    par_an = {pid[2:]: pid for pid, _ in rows if pid.startswith("PA")}
    par_nom = {normaliser(nom): pid for pid, nom in rows}
    return par_an, par_nom


def main() -> int:
    with open(SEED, encoding="utf-8") as f:
        suivies = {r["chaine_id"] for r in csv.DictReader(f)}
    par_an, par_nom = personnes()

    candidats: dict[str, dict] = {}
    for groupe, requete in REQUETES.items():
        rows = wikidata(requete)
        print(f"[ok] Wikidata, {groupe} : {len(rows)} lignes")
        for r in rows:
            yt = r["yt"].strip()
            c = candidats.setdefault(
                yt,
                {
                    "groupe": groupe,
                    "chaine_id": yt,
                    "wikidata": r["item"],
                    "libelle_wikidata": r.get("itemLabel", ""),
                    "classe": r.get("classeLabel", ""),
                    "personne_id": "",
                },
            )
            if groupe == "personnalite" and not c["personne_id"]:
                c["personne_id"] = par_an.get(r.get("an", ""), "") or par_nom.get(
                    normaliser(r.get("itemLabel", "")), ""
                )

    client = Client(get_key("YOUTUBE_API_KEY"))
    ids = list(candidats)
    trouves = {it["id"]: it for it in client.chaines(ids)}
    for yt, c in candidats.items():
        it = trouves.get(yt)
        sn, st = (it or {}).get("snippet", {}), (it or {}).get("statistics", {})
        c.update(
            etat="ok" if it else "introuvable",
            nom_youtube=sn.get("title", "").strip(),
            handle=sn.get("customUrl", ""),
            pays=sn.get("country", ""),
            abonnes=int(st["subscriberCount"]) if "subscriberCount" in st else "",
            nb_videos=int(st.get("videoCount", 0)) if it else "",
            deja_suivie="oui" if yt in suivies else "non",
        )

    rows = sorted(
        candidats.values(),
        key=lambda c: (c["groupe"], c["etat"] != "ok", -(c["abonnes"] or 0)),
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        fields = [
            "groupe", "etat", "deja_suivie", "chaine_id", "handle", "nom_youtube",
            "libelle_wikidata", "wikidata", "classe", "personne_id", "pays", "abonnes",
            "nb_videos",
        ]  # fmt: skip
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    n_ok = sum(1 for c in rows if c["etat"] == "ok")
    n_new = sum(1 for c in rows if c["etat"] == "ok" and c["deja_suivie"] == "non")
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    print(
        f"[ok] {len(rows)} chaînes ({n_ok} existantes, {n_new} pas encore suivies) → {OUT} "
        f"({stamp}, {client.unites} unités de quota)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
