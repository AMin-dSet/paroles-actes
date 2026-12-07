"""List candidate Bluesky accounts from Wikidata (CC0), checked with the public Bluesky API.

Wikidata gives the Bluesky handle (P12361) of people and organisations. This script
asks for two groups:
  - personnalite : living people with a French Parliament (P4123 Assemblée nationale,
    P1808 Sénat) or European Parliament id (P1186, French citizens only)
  - parti        : French political parties
then reads each account's public profile (app.bsky.actor.getProfiles, 25 per request,
public AppView, no authentication) and writes data/out/comptes_bluesky_candidats.csv
with: the account's DID (stable id; handles change), handle, posts and followers,
personne_id (matched on the Assemblée id, else on the normalised full name in
int_personnes), deja_suivi (already in dbt/seeds/comptes_bluesky.csv) and the
account's state (introuvable = deleted, deactivated or wrong handle in Wikidata).

The seed is never modified here: choosing accounts stays a written decision
(docs/methodologie/corpus/comptes_bluesky.md).

Usage:
  python ingestion/reseaux/decouvrir_comptes_bluesky.py
"""

from __future__ import annotations

import csv
import sys
import unicodedata
from pathlib import Path

import duckdb
import requests

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "warehouse.duckdb"
SEED = ROOT / "dbt" / "seeds" / "comptes_bluesky.csv"
OUT = ROOT / "data" / "out" / "comptes_bluesky_candidats.csv"

WDQS = "https://query.wikidata.org/sparql"
APPVIEW = "https://public.api.bsky.app/xrpc"
USER_AGENT = "paroles-actes/0.1 (+https://github.com/AMin-dSet/paroles-actes)"

REQUETES = {
    "personnalite": """
SELECT DISTINCT ?item ?itemLabel ?bsky ?an ?senat ?pe WHERE {
  ?item wdt:P31 wd:Q5; wdt:P12361 ?bsky.
  { ?item wdt:P4123 ?an. } UNION { ?item wdt:P1808 ?senat. }
  UNION { ?item wdt:P1186 ?pe; wdt:P27 wd:Q142. }
  FILTER NOT EXISTS { ?item wdt:P570 []. }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}""",
    "parti": """
SELECT DISTINCT ?item ?itemLabel ?bsky WHERE {
  ?item wdt:P31/wdt:P279* wd:Q7278; wdt:P17 wd:Q142; wdt:P12361 ?bsky.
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


def handle_propre(valeur: str) -> str:
    """Wikidata sometimes stores the handle with a leading @ or as a profile URL."""
    v = valeur.strip()
    for prefixe in ("https://bsky.app/profile/", "http://bsky.app/profile/", "@"):
        if v.startswith(prefixe):
            v = v[len(prefixe) :]
    return v.strip("/").lower()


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


def profils(handles: list[str], session: requests.Session) -> dict[str, dict]:
    """Public profiles by handle (getProfiles: 25 actors per request); unknown ones absent."""
    out: dict[str, dict] = {}
    for i in range(0, len(handles), 25):
        lot = handles[i : i + 25]
        resp = session.get(
            f"{APPVIEW}/app.bsky.actor.getProfiles",
            params=[("actors", h) for h in lot],
            timeout=60,
        )
        resp.raise_for_status()
        for p in resp.json().get("profiles", []):
            out[p["handle"].lower()] = p
    return out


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
    suivis: set[str] = set()
    if SEED.exists():
        with open(SEED, encoding="utf-8") as f:
            suivis = {r["did"] for r in csv.DictReader(f)}
    par_an, par_nom = personnes()

    candidats: dict[str, dict] = {}
    for groupe, requete in REQUETES.items():
        rows = wikidata(requete)
        print(f"[ok] Wikidata, {groupe} : {len(rows)} lignes")
        for r in rows:
            h = handle_propre(r["bsky"])
            mandats = "|".join(
                m for m, k in (("AN", "an"), ("Sénat", "senat"), ("PE", "pe")) if r.get(k)
            )
            c = candidats.setdefault(
                h,
                {
                    "groupe": groupe,
                    "handle_wikidata": h,
                    "wikidata": r["item"],
                    "libelle_wikidata": r.get("itemLabel", ""),
                    "mandats": "",
                    "personne_id": "",
                },
            )
            c["mandats"] = "|".join(sorted(set(filter(None, [*c["mandats"].split("|"), mandats]))))
            if groupe == "personnalite" and not c["personne_id"]:
                c["personne_id"] = par_an.get(r.get("an", ""), "") or par_nom.get(
                    normaliser(r.get("itemLabel", "")), ""
                )

    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    trouves = profils(list(candidats), session)
    for h, c in candidats.items():
        p = trouves.get(h)
        c.update(
            etat="ok" if p else "introuvable",
            did=(p or {}).get("did", ""),
            handle=(p or {}).get("handle", ""),
            nom_bluesky=((p or {}).get("displayName") or "").strip(),
            abonnes=(p or {}).get("followersCount", ""),
            nb_posts=(p or {}).get("postsCount", ""),
            cree_le=((p or {}).get("createdAt") or "")[:10],
            verifie=((p or {}).get("verification") or {}).get("verifiedStatus", ""),
            deja_suivi="oui" if p and p["did"] in suivis else "non",
        )

    rows = sorted(
        candidats.values(),
        key=lambda c: (c["groupe"], c["etat"] != "ok", -(c["abonnes"] or 0)),
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        fields = [
            "groupe", "etat", "deja_suivi", "did", "handle", "nom_bluesky", "libelle_wikidata",
            "wikidata", "mandats", "personne_id", "abonnes", "nb_posts", "cree_le", "verifie",
            "handle_wikidata",
        ]  # fmt: skip
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    n_ok = sum(1 for c in rows if c["etat"] == "ok")
    print(f"[ok] {len(rows)} comptes ({n_ok} existants) → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
