"""Ingest free pictures from Wikimedia Commons: portraits of politicians, logos of groups.

The portraits of the Assemblée's website cannot be reproduced without its agreement;
Commons only holds files under a free licence, which asks to name author and licence.

  - deputies: Wikidata links their number at the Assemblée (P4123) to a picture (P18).
    The surname is compared, so that a wrong number does not show someone else;
  - senators and ministers without such a number: the politician of Wikidata who has the
    same date of birth and the same surname;
  - others and logos: files chosen by hand, dbt/seeds/images_choisies.csv, which also
    replaces the picture found for a person when needed. No logo under a free licence
    exists for some groups (PS, GDR): the page then shows their initials.

Loads raw_images into data/warehouse.duckdb, one row per person, group or party with a
picture: file, author, licence, page on Commons. Small copies of the pictures are kept in
data/raw/images/ (not in git), named after their title: only new ones are downloaded.

Sources: https://www.wikidata.org (CC0), https://commons.wikimedia.org (licence per file)
Usage:
  python ingestion/images/wikimedia.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import re
import sys
import time
import unicodedata
from collections import defaultdict
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import unquote

import duckdb
import pandas as pd
import requests

SPARQL = "https://query.wikidata.org/sparql"
COMMONS = "https://commons.wikimedia.org/w/api.php"
ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "images"
SEED = ROOT / "dbt" / "seeds" / "images_choisies.csv"
DB_PATH = ROOT / "data" / "warehouse.duckdb"
# Wikimedia asks for a name that says what the client is, and not for a browser's name:
# https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
USER_AGENT = f"collecte-images-libres-bot/1.0 python-requests/{requests.__version__}"
LARGEUR = {"personne": 250, "groupe": 330, "parti": 330}  # sizes Commons keeps ready
LOT = 50  # titles per request
ESSAIS = 6
EN_PARALLELE = 2  # downloads at the same time
MAX_ECHECS = 0.05  # above this share of failed downloads, the table is left as it was
PAR_NUMERO = """SELECT ?an ?image ?nom WHERE {
  ?p wdt:P4123 ?an ; wdt:P18 ?image ; rdfs:label ?nom . FILTER(lang(?nom) = "fr") }"""
PAR_NAISSANCE = """SELECT ?p ?naissance ?image ?nom WHERE {
  VALUES ?naissance { %s }
  ?p wdt:P569 ?naissance ; wdt:P106 wd:Q82955 ; wdt:P18 ?image ; rdfs:label ?nom .
  FILTER(lang(?nom) = "fr") }"""
DATES_PAR_REQUETE = 200
LICENCE_LIBRE = re.compile(
    r"^(cc0|cc[ -]by(-sa)?[ -]\d|public domain|pd\b|domaine public|licence ouverte|"
    r"attribution|fal|no restrictions|ogl|european parliament$)",
    re.I,
)
Cible = tuple[str, str]  # ("personne", "PA794930"), ("groupe", "RN"), ("parti", "MoDem")
COLONNES = [
    "type_cible", "cible_id", "fichier", "legende", "copie", "auteur", "licence",
    "licence_url", "page_url",
]  # fmt: skip


# ---------- requests ----------
def lire(url: str, envoi: dict | None = None, **params: object) -> requests.Response:
    """Request that waits as long as the server asks when it is busy (429, 503).

    GET, or POST when there is something to send (long queries).
    """
    methode = "POST" if envoi else "GET"
    for essai in range(ESSAIS):
        r = requests.request(
            methode, url, params=params, data=envoi, timeout=90, headers={"User-Agent": USER_AGENT}
        )
        occupe = r.status_code in (429, 503)
        if not occupe and "json" in r.headers.get("content-type", ""):
            occupe = "error" in r.json()
        if not occupe:
            r.raise_for_status()
            return r
        attente = r.headers.get("retry-after", "")
        time.sleep(min(int(attente) + 1 if attente.isdigit() else 5 * (essai + 1), 90))
    raise requests.ConnectionError(f"serveur occupé : {url}")


def interroger(requete: str) -> list[dict[str, str]]:
    """Rows of a SPARQL query to Wikidata, as {variable: value}."""
    r = lire(SPARQL, envoi={"query": requete, "format": "json"}).json()
    return [{k: v["value"] for k, v in x.items()} for x in r["results"]["bindings"]]


# ---------- who ----------
def normaliser(nom: str) -> set[str]:
    sans_ligature = nom.lower().replace("œ", "oe").replace("æ", "ae")
    sans = unicodedata.normalize("NFD", sans_ligature).encode("ascii", "ignore").decode()
    return set(re.findall(r"[a-z]{2,}", sans))


def meme_personne(nom: str, libelle: str) -> bool:
    """Some word of the surname is in the name given by Wikidata."""
    return bool(normaliser(nom) & normaliser(libelle))


def titre(url: str) -> str:
    """'…/Special:FilePath/Hendrik%20Davi.jpg' -> 'Hendrik Davi.jpg'."""
    return unquote(url.rsplit("/", 1)[-1]).replace("_", " ")


def ajouter(trouves: dict[str, list[str]], personne: str, image: str) -> None:
    fichiers = trouves.setdefault(personne, [])
    if (f := titre(image)) not in fichiers:
        fichiers.append(f)


def par_numero(lignes: list[dict], noms: dict[str, str]) -> dict[str, list[str]]:
    """Pictures of each person known by a number of the Assemblée ('PA794930')."""
    trouves: dict[str, list[str]] = {}
    for x in lignes:
        personne = f"PA{x['an']}"
        if personne not in noms:
            continue
        if not meme_personne(noms[personne], x["nom"]):
            print(f"[écarté] {personne} : {noms[personne]} / {x['nom']}")
            continue
        ajouter(trouves, personne, x["image"])
    return trouves


def par_naissance(
    lignes: list[dict], personnes: dict[str, tuple[str, str]]
) -> dict[str, list[str]]:
    """Pictures of the politicians born that day whose name holds the whole surname.

    personnes: {id: (surname, date of birth)}. Nobody when two politicians match.
    """
    nes = defaultdict(list)
    for x in lignes:
        nes[x["naissance"][:10]].append(x)
    trouves: dict[str, list[str]] = {}
    for personne, (nom, naissance) in personnes.items():
        possibles = [x for x in nes[naissance] if normaliser(nom) <= normaliser(x["nom"])]
        if len({x["p"] for x in possibles}) == 1:
            for x in possibles:
                ajouter(trouves, personne, x["image"])
    return trouves


def portraits(acteurs: list[tuple[str, str, str | None]]) -> dict[str, list[str]]:
    """Possible files for each person (id, surname, date of birth)."""
    trouves = par_numero(interroger(PAR_NUMERO), {a[0]: a[1] for a in acteurs})
    # the source writes a missing date as an XML attribute
    restants = {
        ref: (nom, ne[:10])
        for ref, nom, ne in acteurs
        if ref not in trouves and re.match(r"\d{4}-\d\d-\d\d", ne or "")
    }
    dates = sorted({ne for _, ne in restants.values()})
    lignes = []
    for i in range(0, len(dates), DATES_PAR_REQUETE):
        valeurs = (f'"{d}T00:00:00Z"^^xsd:dateTime' for d in dates[i : i + DATES_PAR_REQUETE])
        lignes += interroger(PAR_NAISSANCE % " ".join(valeurs))
    return trouves | par_naissance(lignes, restants)


def personnes(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, str | None]]:
    """People of the Assemblée's files: deputies, and senators or ministers who spoke there."""
    return con.execute(
        "select acteur_ref, nom, date_naissance from raw_an_acteurs where nom is not null"
    ).fetchall()


def choisir(acteurs: list[tuple[str, str, str | None]]) -> dict[Cible, tuple[list[str], str]]:
    """(type, id) -> (possible files, caption)."""
    voulus = {("personne", p): (f, "") for p, f in sorted(portraits(acteurs).items())}
    with open(SEED, encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            # no file: the picture found does not show the person, better none
            fichiers = [x["fichier"]] if x["fichier"] else []
            voulus[x["type_cible"], x["cible_id"]] = (fichiers, x["legende"])
    return voulus


# ---------- files ----------
def texte(champ: dict | None) -> str:
    brut = re.sub(r"<[^>]+>", " ", (champ or {}).get("value", ""))
    return re.sub(r"\s+", " ", html.unescape(brut)).strip()


def annee(meta: dict) -> int:
    """Year the picture was taken, 0 when unknown."""
    annees = [
        int(a) for a in re.findall(r"\b(19\d\d|20\d\d)\b", texte(meta.get("DateTimeOriginal")))
    ]
    return max((a for a in annees if a <= date.today().year), default=0)


def fiche(info: dict) -> dict | None:
    """What the page needs to know of a file; None without a clear free licence."""
    meta = info.get("extmetadata", {})
    licence = texte(meta.get("LicenseShortName"))
    if not LICENCE_LIBRE.match(licence):
        return None
    return {
        "vignette": info.get("thumburl") or info["url"],
        "auteur": texte(meta.get("Artist"))[:120] or "auteur inconnu",
        "licence": licence,
        "licence_url": texte(meta.get("LicenseUrl")) or None,
        "page_url": info["descriptionurl"],
        "annee": annee(meta),
    }


def fiches(fichiers: list[str], largeur: int) -> Iterator[tuple[str, dict]]:
    for i in range(0, len(fichiers), LOT):
        lot = [f"File:{f}" for f in fichiers[i : i + LOT]]
        requete = lire(
            COMMONS,
            action="query",
            format="json",
            titles="|".join(lot),
            prop="imageinfo",
            iiprop="url|extmetadata",
            iiurlwidth=largeur,
            iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|DateTimeOriginal",
        ).json()["query"]
        demandes = {n["to"]: n["from"] for n in requete.get("normalized", [])}
        for page in requete["pages"].values():
            nom = demandes.get(page["title"], page["title"]).removeprefix("File:")
            if "imageinfo" not in page:
                print(f"[absent de Commons] {nom}")
            elif (f := fiche(page["imageinfo"][0])) is None:
                print(f"[licence non retenue] {nom}")
            else:
                yield nom, f


def copie(fichier: str, vignette: str) -> str:
    """Name of the local copy: stable, and without the accents of the title."""
    suffixe = Path(vignette.split("?")[0]).suffix.lower()
    return hashlib.sha1(fichier.encode()).hexdigest()[:12] + suffixe


def telecharger(url: str, chemin: Path) -> None:
    contenu = lire(url).content
    tmp = chemin.with_suffix(".part")
    tmp.write_bytes(contenu)
    tmp.replace(chemin)


def completer(vignettes: dict[str, str], dossier: Path) -> set[str]:
    """Download the copies that are missing ({name: address}); gives those that failed."""

    def une(nom: str) -> str | None:
        try:
            telecharger(vignettes[nom], dossier / nom)
        except requests.RequestException as e:
            print(f"[échec] {vignettes[nom]} : {e}")
            return nom
        return None

    manquantes = [nom for nom in vignettes if not (dossier / nom).exists()]
    with ThreadPoolExecutor(EN_PARALLELE) as ex:
        echecs = {nom for nom in ex.map(une, manquantes) if nom}
    print(f"[images] {len(manquantes) - len(echecs)} nouvelles, {len(echecs)} échecs")
    return echecs


def collecter(voulus: dict[Cible, tuple[list[str], str]], dossier: Path) -> list[dict]:
    connues: dict[tuple[int, str], dict] = {}
    for largeur in sorted(set(LARGEUR.values())):
        noms = sorted(
            {f for (t, _), (fs, _) in voulus.items() if LARGEUR[t] == largeur for f in fs}
        )
        connues |= {(largeur, nom): f for nom, f in fiches(noms, largeur)}
    lignes, vignettes = [], {}
    for (type_cible, cible_id), (fichiers, legende) in voulus.items():
        possibles = [(f, connues.get((LARGEUR[type_cible], f))) for f in fichiers]
        possibles = [(f, x) for f, x in possibles if x]
        if not possibles:
            continue
        # several pictures: the latest one, the first of them when the year is the same
        fichier, x = max(possibles, key=lambda c: c[1]["annee"])
        local = copie(fichier, x["vignette"])
        vignettes[local] = x["vignette"]
        lignes.append(
            {"type_cible": type_cible, "cible_id": cible_id, "fichier": fichier}
            | {"legende": legende or None, "copie": local}
            | {k: x[k] for k in ("auteur", "licence", "licence_url", "page_url")}
        )
    echecs = completer(vignettes, dossier)
    if len(echecs) > MAX_ECHECS * len(vignettes):
        raise requests.ConnectionError(f"{len(echecs)} images sur {len(vignettes)} non reçues")
    return [x for x in lignes if x["copie"] not in echecs]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(args.db), read_only=True)
    acteurs = personnes(con)
    con.close()  # the downloads are long: leave the database to others
    df = pd.DataFrame(collecter(choisir(acteurs), RAW_DIR), columns=COLONNES)
    con = duckdb.connect(str(args.db))
    con.execute("CREATE OR REPLACE TABLE raw_images AS SELECT * FROM df")
    con.close()
    print(f"[ok] {len(df)} images : {df['type_cible'].value_counts().to_dict()} → {args.db.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
