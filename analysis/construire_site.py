"""Build the local website: one page that compares, for a chosen theme, how outlets,
political families and people talk about it.

The page itself lives in site/ (index.html, style.css, app.js: no framework, no build
step). This script reads the dbt marts, writes the data next to a copy of the page in
data/out/site/, and the result opens with a double click: data files are scripts
(window.PA...), because a browser does not let a page opened from disk fetch JSON.
No server also means no lock on the warehouse: collections and dbt can run meanwhile.

  data/out/site/donnees/index.js     themes, actors, events, periods, thresholds
  data/out/site/donnees/<theme>.js   everything about one theme, loaded on demand
  data/out/site/donnees/images.js    portraits and logos, with their credits
  data/out/site/donnees/fils.js      laws on the same subject, see construire_fils.py
  data/out/site/donnees/lois/        "Lois" tab, see construire_lois.py
  data/out/site/donnees/elus/        "Élus" tab, see construire_elus.py
  data/out/site/donnees/partis/      "Partis" tab, see construire_partis.py

Measures are computed in dbt (mart_themes_*); this script only selects, groups days into
weeks when there are too many, cuts short quotes and shortens word lists for display.
Press: titles and links only, never summaries (they stay in the warehouse).

EXPERIMENTAL: see docs/methodologie/comparaison_acteurs.md.

Usage:
  python analysis/construire_site.py [--out data/out/site] [--ouvrir]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import unicodedata
import webbrowser
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

import duckdb
import yaml  # installed with dbt
from construire_elus import construire_elus
from construire_fils import construire_fils
from construire_images import construire_images
from construire_lois import construire_lois
from construire_partis import construire_partis
from graph_positions import reference_url

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.duckdb"
DBT_PROJECT = ROOT / "dbt" / "dbt_project.yml"
SITE_SRC = ROOT / "site"
OUT_DIR = ROOT / "data" / "out" / "site"

# Curves of the chronology: same sources as analysis/graph_chronologie.py.
SOURCES = {
    "an_seance": "Assemblée nationale, interventions en séance",
    "dila": "Exécutif, discours et interviews hors séance de l'Assemblée (vie-publique.fr)",
    "youtube": "YouTube, titres des chaînes suivies",
}
DEBUT = date(2022, 7, 1)

# Outlet types of the seed, gathered in a few headings; unknown types come last.
RUBRIQUES_MEDIAS = {
    "Presse quotidienne": ["presse quotidienne", "presse gratuite", "presse économique"],
    "Hebdomadaires, mensuels et magazines": ["presse hebdomadaire", "presse mensuelle",
                                             "presse magazine"],
    "Radios et télévisions": ["service public", "chaîne", "télévision", "radio"],
    "Sites d'information": ["pure player"],
}  # fmt: skip

# thresholds quoted on the page, read where dbt reads them
SEUILS = (
    "min_documents_acteur",
    "min_articles_vocabulaire",
    "min_passages_vocabulaire",
    "longueur_resume_comparable",
)

MAX_JOURS = 45  # beyond this many days, the press strip is drawn by week
N_MOTS = 12
N_ARTICLES = 6
N_PASSAGES = 3
CONTEXTE = 130  # characters kept on each side of the matched word in a quote
MIN_MOTS_PASSAGE = 25


def rubrique(type_media: str) -> str:
    for nom, debuts in RUBRIQUES_MEDIAS.items():
        if any(type_media.startswith(d) for d in debuts):
            return nom
    return "Autres"


def racine(mot: str) -> str:
    """Crude singular, only to spot 'raciste' / 'racistes' in the same list."""
    return re.sub(r"[sx]$", "", mot)


def reduire_termes(termes: list[tuple[str, int]], n: int = N_MOTS) -> list[tuple[str, int]]:
    """Shorten a ranked list of (term, documents) for display.

    - plural and singular of the same term: the better ranked one is kept;
    - a word almost always used inside a longer listed expression gives way to it
      ('emmanuel' to 'emmanuel macron', 'submersion' to 'submersion migratoire').
    """
    cles = [tuple(racine(m) for m in re.split(r"[ ']", t)) for t, _ in termes]

    def contenu(court: tuple, long: tuple) -> bool:
        k = len(court)
        return k < len(long) and any(long[i : i + k] == court for i in range(len(long) - k + 1))

    gardes, vus = [], set()
    for i, (terme, docs) in enumerate(termes):
        if cles[i] in vus:
            continue
        absorbe = any(
            contenu(cles[i], cles[j]) and termes[j][1] >= 0.6 * docs
            for j in range(len(termes))
            if j != i
        )
        if absorbe:
            continue
        vus.add(cles[i])
        gardes.append((terme, docs))
        if len(gardes) == n:
            break
    return gardes


class _Lettres(dict):
    """Table for str.translate: character -> lowercase, without accent, one character at
    most (a separate combining accent gives none). Filled as characters are met."""

    def __missing__(self, code: int) -> str:
        car = chr(code)
        if car == "’":
            base = "'"
        elif car.isspace():
            base = " "
        else:
            decompose = unicodedata.normalize("NFD", car.lower())
            base = "".join(c for c in decompose if not unicodedata.combining(c))[:1]
        self[code] = base
        return base


LETTRES = _Lettres()


def normaliser(texte: str) -> tuple[str, Sequence[int]]:
    """Text normalised as in the dbt macro normaliser_texte (lowercase, no accents,
    straight apostrophes, single spaces), with the original index of each character."""
    norme = texte.translate(LETTRES)
    if len(norme) == len(texte) and "  " not in norme:
        return norme, range(len(texte))  # usual case: same positions
    sortie, index = [], []
    for i, car in enumerate(texte):
        base = LETTRES[ord(car)]
        if base and not (base == " " and sortie and sortie[-1] == " "):
            sortie.append(base)
            index.append(i)
    return "".join(sortie), index


def extrait(texte: str, motif: re.Pattern, contexte: int = CONTEXTE) -> list[str] | None:
    """Quote around the first match of the theme: [before, matched word, after], cut at
    word limits, with … where the paragraph goes on. Exact characters of the source."""
    norme, index = normaliser(texte)
    m = motif.search(norme)
    if not m:
        return None
    debut, fin = index[m.start()], index[m.end() - 1] + 1
    while fin < len(texte) and texte[fin].isalpha():  # "immigr" -> "immigration"
        fin += 1
    a, b = max(0, debut - contexte), min(len(texte), fin + contexte)
    if a > 0:
        espace = texte.find(" ", a, debut)
        a = espace + 1 if espace != -1 else debut
    if b < len(texte):
        espace = texte.rfind(" ", fin, b)
        b = espace if espace != -1 else fin
    return [
        ("… " if a > 0 else "") + texte[a:debut],
        texte[debut:fin],
        texte[fin:b] + (" …" if b < len(texte) else ""),
    ]


def semaines(points: list[tuple[date, int, int]]) -> list[tuple[date, int, int]]:
    """Daily (day, n, total) summed by week, dated by its Monday."""
    somme: dict[date, list[int]] = defaultdict(lambda: [0, 0])
    for jour, n, total in points:
        lundi = jour - timedelta(days=jour.weekday())
        somme[lundi][0] += n
        somme[lundi][1] += total
    return [(j, *v) for j, v in sorted(somme.items())]


def arrondi(x: float | None) -> float | None:
    return None if x is None else round(x, 5)


def ecrire(chemin: Path, fonction: str, donnees) -> int:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    corps = json.dumps(donnees, ensure_ascii=False, separators=(",", ":"), default=str)
    # U+2028/2029 end a line in older JavaScript engines
    corps = corps.replace("\u2028", " ").replace("\u2029", " ")
    chemin.write_text(f"window.PA.{fonction}({corps});\n", encoding="utf-8")
    return chemin.stat().st_size


class Lecture:
    """Everything read once from the warehouse, then split by theme."""

    def __init__(self, db: Path):
        self.con = duckdb.connect(str(db), read_only=True)
        q = self.q
        self.themes = q(
            "select theme_id, libelle, motif, exclusion, commentaire from themes order by libelle"
        )
        self.medias = q(
            """select distinct m.media_id, m.nom, m.type_media, m.url_site
               from medias m join mart_themes_acteurs a
                 on a.type_acteur = 'media' and a.acteur_id = m.media_id
               order by m.nom"""
        )
        self.familles = q(
            """select distinct a.acteur_id, coalesce(f.ordre, 0) as ordre
               from mart_themes_acteurs a left join familles_politiques f on f.famille = a.acteur_id
               where a.type_acteur = 'famille' order by ordre, 1"""
        )
        self.evenements = q(
            """select evenement_id, libelle, date_debut, date_fin, themes, lien_type,
                      lien_ref, reference_libelle, statut
               from int_evenements order by date_debut"""
        )
        self.jours_presse = q(
            """select debut_pas, sum(n_documents)::int from mart_themes_acteurs_temps
               where type_acteur = 'media' and theme_id = (select min(theme_id) from themes)
               group by 1 order by 1"""
        )
        self.personnes = {
            r[0]: r[1:]
            for r in q(
                """select personne_id, nom_complet, famille, fonction
                   from int_personnes__familles"""
            )
        }
        # those who have a page of their own in the "Élus" tab
        self.elus = [r[0] for r in q("select personne_id from mart_elus order by 1")]
        variables = yaml.safe_load(DBT_PROJECT.read_text(encoding="utf-8"))["vars"]
        # every label a person can have: families with a group first, then parties without
        self.partis = [
            r[0]
            for r in self.q(
                """select famille from int_personnes__familles
                   group by famille order by min(ordre_famille), famille"""
            )
        ]
        self.seuils = {k: variables[k] for k in SEUILS}

    def q(self, sql: str, params: list | None = None) -> list[tuple]:
        return self.con.execute(sql, params or []).fetchall()

    def par_theme(self, sql: str) -> dict[str, list[tuple]]:
        """Rows grouped by their first column (theme_id)."""
        out: dict[str, list[tuple]] = defaultdict(list)
        for r in self.q(sql):
            out[r[0]].append(r[1:])
        return out

    def charger(self) -> None:
        self.chrono = self.par_theme(
            f"""select theme_id, source, mois::date, n_documents_theme, n_documents
                from mart_themes_mois
                where donnees_suffisantes and source in ('an_seance', 'dila', 'youtube')
                  and mois >= date '{DEBUT}' and mois < date_trunc('month', current_date)
                order by mois"""
        )
        # executive: members who speak of the theme, against the average headcount
        self.executif = self.par_theme(
            f"""select theme_id, mois::date, n_membres_theme, effectif_moyen
                from mart_themes_executif_mois
                where mois >= date '{DEBUT}' and mois < date_trunc('month', current_date)
                order by mois"""
        )
        # people: kept when they speak of the theme or are named about it in the press
        self.acteurs = self.par_theme(
            """select theme_id, type_acteur, acteur_id, periode, n_documents_theme, n_documents,
                      part, ic95_bas, ic95_haut, donnees_suffisantes
               from mart_themes_acteurs
               where type_acteur <> 'personne' or n_documents_theme > 0"""
        )
        self.temps = self.par_theme(
            """select t.theme_id, t.type_acteur, t.acteur_id, t.periode, t.debut_pas,
                      t.n_documents_theme, t.n_documents
               from mart_themes_acteurs_temps t
               join mart_themes_acteurs a using (theme_id, type_acteur, acteur_id, periode)
               where t.type_acteur <> 'personne'
                  or (a.n_documents_theme > 0 and a.donnees_suffisantes)
               order by t.debut_pas"""
        )
        self.mots = self.par_theme(
            """select theme_id, type_acteur, acteur_id, periode, terme, n_docs
               from mart_themes_vocabulaire order by rang"""
        )
        self.articles = self.par_theme(
            """select theme_id, media_id, titre, url, jour, document_id
               from int_presse__articles_themes order by date_article desc, url"""
        )
        self.citations = self.par_theme(
            "select theme_id, document_id, media_id, personne_id from int_presse__citations_themes"
        )
        self.orateurs = self.par_theme(
            """select t.theme_id, t.periode, t.acteur_id, p.acteur_id, count(*) as n
               from int_acteurs__documents_themes t
               join int_acteurs__documents_themes p using (theme_id, document_id)
               where t.type_acteur = 'famille' and p.type_acteur = 'personne'
               group by 1, 2, 3, 4
               qualify row_number() over (
                   partition by t.theme_id, t.periode, t.acteur_id
                   order by n desc, p.acteur_id) <= 5
               order by n desc, p.acteur_id"""
        )
        # latest paragraphs, one per sitting so that three quotes are three moments
        self.passages = self.par_theme(
            f"""with p as (
                   select t.theme_id, t.type_acteur, t.periode, t.acteur_id, t.document_id, t.jour,
                          split_part(t.document_id, '#', 1) as cr,
                          try_cast(split_part(t.document_id, '#', 2) as integer) as ordre
                   from int_acteurs__documents_themes t
                   join mart_themes_acteurs a using (theme_id, type_acteur, acteur_id, periode)
                   where t.type_acteur <> 'media' and a.donnees_suffisantes),
                longs as (
                   select p.*, i.personne_id, i.texte from p
                   join stg_an__cr_interventions i
                     on i.compte_rendu_uid = p.cr and i.ordre_absolu_seance = p.ordre
                   where i.nb_mots >= {MIN_MOTS_PASSAGE}),
                un_par_seance as (
                   select * from longs
                   qualify row_number() over (
                       partition by theme_id, type_acteur, periode, acteur_id, cr
                       order by ordre) = 1)
                select theme_id, type_acteur, periode, acteur_id, personne_id, jour,
                       document_id, texte
                from un_par_seance
                qualify row_number() over (
                    partition by theme_id, type_acteur, periode, acteur_id
                    order by jour desc, cr desc) <= {N_PASSAGES}
                order by jour desc, document_id"""
        )


def donnees_index(lu: Lecture) -> dict:
    jours = [j for j, _ in lu.jours_presse]
    return {
        "genere": date.today().isoformat(),
        "themes": [{"id": t[0], "nom": t[1]} for t in lu.themes],
        "rubriques": [*RUBRIQUES_MEDIAS, "Autres"],
        "medias": {
            m[0]: {"nom": m[1], "rubrique": rubrique(m[2]), "type": m[2], "site": m[3]}
            for m in lu.medias
        },
        "familles": [f[0] for f in lu.familles],
        "partis": lu.partis,
        "personnes": {k: [v[0], v[1], v[2] or ""] for k, v in lu.personnes.items()},
        "elus": [p for p in lu.elus if p in lu.personnes],
        "presse": {"debut": jours[0], "fin": jours[-1], "jours": lu.jours_presse},
        "seuils": lu.seuils,
        "sources": SOURCES,
    }


def ajouter_membres(dila: list[list], executif: Sequence[tuple]) -> None:
    """Append to each executive month the members who spoke of the theme and the
    average headcount (one decimal), when that month has both measures."""
    par_mois = {mois: (n, effectif) for mois, n, effectif in executif}
    for ligne in dila:
        if ligne[0] in par_mois:
            n, effectif = par_mois[ligne[0]]
            ligne += [n, round(effectif, 1)]


def donnees_theme(lu: Lecture, theme: tuple) -> dict:
    theme_id, libelle, motif, exclusion, commentaire = theme
    regex = re.compile(motif)

    chrono: dict[str, list] = {s: [] for s in SOURCES}
    for source, mois, n, total in lu.chrono[theme_id]:
        chrono[source].append([mois, n, total])
    ajouter_membres(chrono["dila"], lu.executif[theme_id])

    par_semaine = len(lu.jours_presse) > 0 and (
        (lu.jours_presse[-1][0] - lu.jours_presse[0][0]).days + 1 > MAX_JOURS
    )

    # actors, keyed "type|id|period"
    acteurs: dict[str, dict] = {}
    for type_, id_, periode, n, total, part, bas, haut, ok in lu.acteurs[theme_id]:
        acteurs[f"{type_}|{id_}|{periode}"] = {
            "n": n, "total": total, "part": arrondi(part), "bas": arrondi(bas),
            "haut": arrondi(haut), "ok": ok,
        }  # fmt: skip
    temps = defaultdict(list)
    for type_, id_, periode, debut, n, total in lu.temps[theme_id]:
        temps[f"{type_}|{id_}|{periode}"].append((debut, n, total))
    for cle, points in temps.items():
        if cle.startswith("media|") and par_semaine:
            points = semaines(points)
        acteurs[cle]["temps"] = points

    mots = defaultdict(list)
    for type_, id_, periode, terme, n in lu.mots[theme_id]:
        mots[f"{type_}|{id_}|{periode}"].append((terme, n))
    for cle, termes in mots.items():
        acteurs[cle]["mots"] = reduire_termes(termes)

    for periode, famille, personne, n in lu.orateurs[theme_id]:
        acteurs[f"famille|{famille}|{periode}"].setdefault("orateurs", []).append([personne, n])

    for type_, periode, id_, personne, jour, doc, texte in lu.passages[theme_id]:
        cite = extrait(texte, regex)
        if cite:
            acteurs[f"{type_}|{id_}|{periode}"].setdefault("passages", []).append(
                {"qui": personne, "jour": jour, "url": reference_url("an_intervention", doc),
                 "texte": cite}
            )  # fmt: skip

    # press articles, then who is named in them
    titres = {}
    for media, titre, url, jour, doc in lu.articles[theme_id]:
        titres[doc] = [media, titre, url, jour]
        liste = acteurs[f"media|{media}|presse"].setdefault("articles", [])
        if len(liste) < N_ARTICLES:
            liste.append([titre, url, jour])
    cites_media: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    presse_personne: dict[str, dict] = {}
    docs_personne = defaultdict(set)
    for doc, media, personne in lu.citations[theme_id]:
        cites_media[media][personne] += 1
        docs_personne[personne].add(doc)
    for media, cites in cites_media.items():
        acteurs[f"media|{media}|presse"]["cites"] = sorted(
            cites.items(), key=lambda x: (-x[1], lu.personnes[x[0]][0])
        )[:8]
    for personne, docs in docs_personne.items():
        par_media: dict[str, int] = defaultdict(int)
        for d in docs:
            par_media[titres[d][0]] += 1
        # titres is ordered from the latest article to the oldest
        derniers = [t for d, t in titres.items() if d in docs][:N_ARTICLES]
        presse_personne[personne] = {
            "n": len(docs),
            "medias": sorted(par_media.items(), key=lambda x: (-x[1], x[0])),
            "articles": derniers,
        }

    evenements = [
        {"id": e[0], "nom": e[1], "debut": e[2], "fin": e[3] if e[3] != e[2] else None,
         "ref": e[7], "url": reference_url(e[5], e[6]), "statut": e[8]}
        for e in lu.evenements
        if theme_id in (e[4] or "").split("|") and e[2] >= DEBUT
    ]  # fmt: skip

    return {
        "id": theme_id,
        "nom": libelle,
        "motif": motif,
        "exclusion": exclusion,
        "commentaire": commentaire,
        "chrono": chrono,
        "evenements": evenements,
        "pas_presse": "semaine" if par_semaine else "jour",
        "acteurs": acteurs,
        "presse": presse_personne,
        "n_presse": len(titres),
    }


def copier_page(out: Path) -> None:
    """Copy the pages, their scripts, styles and images: everything but the data."""
    shutil.copytree(SITE_SRC, out, dirs_exist_ok=True)


def construire(db: Path, out: Path) -> None:
    lu = Lecture(db)
    lu.charger()
    copier_page(out)
    ecrire(out / "donnees" / "index.js", "index", donnees_index(lu))
    tailles = [
        ecrire(out / "donnees" / f"{t[0]}.js", "theme", donnees_theme(lu, t)) for t in lu.themes
    ]
    n_fils = construire_fils(lu.con, out / "donnees" / "fils.js", ecrire)
    n_lois, taille_lois = construire_lois(lu.con, out / "donnees" / "lois", ecrire)
    rangs, taille_elus = construire_elus(lu.con, out / "donnees" / "elus", ecrire, extrait)
    n_partis, taille_partis = construire_partis(lu.con, out / "donnees" / "partis", ecrire, rangs)
    n_images = construire_images(lu.con, out, ecrire)
    lu.con.close()
    print(
        f"[ok] site : {len(tailles)} thèmes, {sum(tailles) / 1e6:.1f} Mo "
        f"(le plus lourd : {max(tailles) / 1e3:.0f} ko) ; {n_lois} lois, "
        f"{taille_lois / 1e6:.1f} Mo ; {len(rangs.elus)} élus, "
        f"{taille_elus / 1e6:.1f} Mo ; {n_partis} partis, {taille_partis / 1e6:.1f} Mo ; "
        f"{n_fils} fils de lois ; {n_images} portraits et logos"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DB_PATH)
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    ap.add_argument("--ouvrir", action="store_true", help="ouvrir la page dans le navigateur")
    args = ap.parse_args()
    construire(args.db, args.out)
    page = (args.out / "index.html").resolve()
    print(f"     à ouvrir dans le navigateur : {page.as_uri()}")
    if args.ouvrir:
        webbrowser.open(page.as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
