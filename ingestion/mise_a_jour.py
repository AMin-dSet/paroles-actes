"""Automatic update, meant for a scheduled task: sources, then dbt, then the website.

1. Each source is loaded only when it has something new:
     - presse  : RSS feeds, unless collected less than 6 hours ago;
     - dila    : speeches of the executive (vie-publique.fr);
     - debats  : reports of the Assemblée's sittings (17th legislature);
     - votes   : roll calls, people and mandates of the Assemblée (17th legislature);
     - dossiers: legislative files of the Assemblée (17th legislature);
     - lois    : laws of the Journal officiel and files of Légifrance;
     - resumes : summaries of laws written by vie-publique.fr (RSS feed);
     - images  : portraits and logos of Wikimedia Commons, once a week.
   Except for the press and the images, the server is asked first what was last published,
   and nothing is downloaded when that publication is already loaded. The Assemblée
   publishes its archives again even when nothing is new: only their new or changed files
   are downloaded (common/archive_publiee.py), and an archive with the same contents is
   not loaded again.
2. If anything was loaded, `dbt build` runs once for all sources.
3. If the build succeeded, the website is written again (data/out/site).

A step that fails does not stop the other sources, and is tried again at the next run.
Output goes to data/logs/mise_a_jour_<date>.log (appended, one file per day); what is
already loaded is kept in data/logs/mise_a_jour.json. Exit code 1 if a step failed.
An archive published again is also loaded when its loading script has changed. After
loading other files by hand (make ingest...), use --forcer to load the latest ones again.

The task starts at logon and every 12 hours after (scripts/planifier_mise_a_jour.ps1,
pythonw.exe: no window). Commands run by hand (make build...) write to the same
database: DuckDB accepts one writer at a time, so not while an update runs.

The 16th legislature is over: its files are downloaded once. The DILA and debates files
are complete at each publication, so earlier ones downloaded by this script
(*_publie_*) are deleted once the new one is loaded; files downloaded by the make
commands are left alone.

Usage:
  python ingestion/mise_a_jour.py [--forcer votes,lois] [--sources presse,dila]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from collections.abc import Callable
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import TextIO

import requests

ICI = Path(__file__).resolve().parent
for dossier in ("common", "debats", "discours", "lois", "votes"):
    sys.path.insert(0, str(ICI / dossier))
import an_comptes_rendus  # noqa: E402
import an_dossiers  # noqa: E402
import an_scrutins  # noqa: E402
import dila_discours  # noqa: E402
import lois_publiees  # noqa: E402
import resumes_vie_publique  # noqa: E402
from archive_publiee import empreinte, synchroniser  # noqa: E402
from planifie import DBT, LOG_DIR, PYTHON, ROOT, base_reservee, run  # noqa: E402

ETAT = LOG_DIR / "mise_a_jour.json"
DELAI_PRESSE = timedelta(hours=6)
DELAI_IMAGES = timedelta(days=7)
LEGS = (16, 17)  # loaded together
LEG = LEGS[-1]  # current legislature
USER_AGENT = dila_discours.USER_AGENT


# ---------- state ----------
def lire_etat(chemin: Path = ETAT) -> dict:
    """What is loaded: {"charge": {source: version}, "contenu": {source: fingerprint of the
    archives}, "a_refaire": [steps]}."""
    try:
        etat = json.loads(chemin.read_text(encoding="utf-8"))
        return {
            "charge": dict(etat["charge"]),
            "contenu": dict(etat.get("contenu", {})),
            "a_refaire": list(etat["a_refaire"]),
        }
    except (OSError, ValueError, KeyError, TypeError):
        return {"charge": {}, "contenu": {}, "a_refaire": []}


def ecrire_etat(etat: dict, chemin: Path = ETAT) -> None:
    tmp = chemin.with_suffix(".part")
    tmp.write_text(json.dumps(etat, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(chemin)


# ---------- published files ----------
def publication(url: str) -> datetime:
    """Publication time of a file on its server (Last-Modified header)."""
    r = requests.head(url, timeout=60, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    return parsedate_to_datetime(r.headers["Last-Modified"])


def nom_publie(prefixe: str, version: str, suffixe: str) -> str:
    quand = datetime.fromisoformat(version)
    return f"{prefixe}_publie_{quand:%Y-%m-%d_%H%M}{suffixe}"


def perimes(actuel: Path, prefixe: str) -> list[Path]:
    """Files of earlier publications downloaded by this script."""
    return sorted(p for p in actuel.parent.glob(f"{prefixe}_publie_*") if p != actuel)


# ---------- sources ----------
@dataclass
class Source:
    nom: str
    urls: tuple[str, ...]  # none: the source is due after a delay
    # downloads the files of a version and gives the loading command
    preparer: Callable[[str], list[str]]
    # called once the version is loaded
    ranger: Callable[[str], list[Path]] = field(default=lambda version: [])
    # how to know the latest version, when not the dates of the urls
    derniere: Callable[[], str] | None = None
    delai: timedelta = DELAI_PRESSE
    # archives loaded for a version, when it may be the same contents published again
    archives: Callable[[str], list[Path]] | None = None

    def version(self, chargee: str | None, maintenant: datetime) -> str | None:
        """Version to load now, or None when there is nothing new."""
        if self.derniere:
            en_ligne = self.derniere()
            return None if en_ligne == chargee else en_ligne
        if not self.urls:
            if chargee and maintenant - datetime.fromisoformat(chargee) < self.delai:
                return None
            return maintenant.isoformat(timespec="seconds")
        en_ligne = max(publication(u) for u in self.urls).isoformat()
        return None if en_ligne == chargee else en_ligne

    def contenu(self, version: str, script: str) -> str | None:
        """What a version loads: its archives and the script that reads them. None when
        it cannot be compared."""
        archives = self.archives(version) if self.archives else []
        if not archives or not all(a.exists() for a in archives):
            return None
        code = (ROOT / script).read_text(encoding="utf-8")
        return f"{empreinte(archives)} {hashlib.sha256(code.encode()).hexdigest()[:8]}"


def fichier_dila(version: str) -> Path:
    return dila_discours.RAW_DIR / nom_publie("vp_discours", version, ".json")


def preparer_dila(version: str) -> list[str]:
    chemin = dila_discours.download(fichier_dila(version))
    return ["ingestion/discours/dila_discours.py", "--json", str(chemin)]


def fichier_debats(version: str) -> Path:
    return an_comptes_rendus.RAW_DIR / str(LEG) / nom_publie("syseron", version, ".xml.zip")


def copies_debats(leg: int) -> list[Path]:
    """Local copies of the reports of a legislature, the latest last."""
    dossier = an_comptes_rendus.RAW_DIR / str(leg)
    return sorted(dossier.glob("syseron_*.xml.zip"), key=lambda p: p.stat().st_mtime)


def archives_debats(version: str) -> list[Path]:
    seizieme = an_comptes_rendus.RAW_DIR / "16" / "syseron_16.xml.zip"
    return [(copies_debats(16) or [seizieme])[-1], fichier_debats(version)]


def preparer_debats(version: str) -> list[str]:
    zips = seizieme, actuelle = archives_debats(version)
    if not seizieme.exists():
        synchroniser(an_comptes_rendus.URL.format(leg=16), seizieme)
    synchroniser(
        an_comptes_rendus.URL.format(leg=LEG), actuelle, (copies_debats(LEG) or [actuelle])[-1]
    )
    return ["ingestion/debats/an_comptes_rendus.py", *(x for z in zips for x in ("--zip", str(z)))]


# votes, dossiers: fixed names, replaced at each publication; the loaders take them as they
# are, and download those of the 16th legislature when missing
def archives_votes(version: str) -> list[Path]:
    noms = ("Scrutins_{}.json.zip", "AMO20_organes_{}.json.zip")
    return [an_scrutins.RAW_DIR / nom.format(leg) for nom in noms for leg in LEGS]


def preparer_votes(version: str) -> list[str]:
    for url, nom in (
        (an_scrutins.SCRUTINS_URL, f"Scrutins_{LEG}.json.zip"),
        (an_scrutins.ORGANES_URL, f"AMO20_organes_{LEG}.json.zip"),
    ):
        synchroniser(url.format(leg=LEG), an_scrutins.RAW_DIR / nom)
    return ["ingestion/votes/an_scrutins.py"]


def archives_dossiers(version: str) -> list[Path]:
    return [an_dossiers.fichier(leg) for leg in LEGS]


def preparer_dossiers(version: str) -> list[str]:
    synchroniser(an_dossiers.URL.format(leg=LEG), an_dossiers.fichier(LEG))
    return ["ingestion/lois/an_dossiers.py"]


SOURCES = (
    Source("presse", (), lambda version: ["ingestion/presse/rss.py"]),
    Source(
        "dila",
        (dila_discours.URL,),
        preparer_dila,
        lambda v: perimes(fichier_dila(v), "vp_discours"),
    ),
    Source(
        "debats",
        (an_comptes_rendus.URL.format(leg=LEG),),
        preparer_debats,
        lambda v: perimes(fichier_debats(v), "syseron"),
        archives=archives_debats,
    ),
    Source(
        "votes",
        (an_scrutins.SCRUTINS_URL.format(leg=LEG), an_scrutins.ORGANES_URL.format(leg=LEG)),
        preparer_votes,
        archives=archives_votes,
    ),
    Source(
        "dossiers",
        (an_dossiers.URL.format(leg=LEG),),
        preparer_dossiers,
        archives=archives_dossiers,
    ),
    Source(
        "lois",
        (),
        lambda version: ["ingestion/lois/lois_publiees.py"],
        derniere=lois_publiees.derniere_archive,
    ),
    Source(
        "resumes",
        (),
        lambda version: ["ingestion/lois/resumes_vie_publique.py"],
        derniere=resumes_vie_publique.derniere_version,
    ),
    # after the votes, which bring the names of new members
    Source("images", (), lambda version: ["ingestion/images/wikimedia.py"], delai=DELAI_IMAGES),
)


# ---------- steps ----------
def charger(source: Source, etat: dict, forcer: bool, log: TextIO) -> bool:
    """Load one source if it has something new; False when a step failed."""
    chargee = None if forcer else etat["charge"].get(source.nom)
    try:
        version = source.version(chargee, datetime.now())
        if version is None:
            log.write(f"{source.nom} : rien de nouveau depuis {chargee}\n")
            return True
        log.write(f"{source.nom} : version {version}\n")
        log.flush()
        with redirect_stdout(log):
            commande = source.preparer(version)
        contenu = source.contenu(version, commande[0])
    except (requests.RequestException, zipfile.BadZipFile, OSError, KeyError, ValueError) as e:
        log.write(f"{source.nom} : échec, {type(e).__name__} : {e}\n")
        return False
    if contenu and not forcer and contenu == etat["contenu"].get(source.nom):
        log.write(f"{source.nom} : même contenu que la version chargée, rien à refaire\n")
    else:
        # forgotten first: a load that stops halfway must be done again, whatever comes next
        if etat["contenu"].pop(source.nom, None):
            ecrire_etat(etat)
        if run([str(PYTHON), *commande], ROOT, log):
            return False
        # computed again: the first load downloads the archives of the 16th legislature
        if contenu := source.contenu(version, commande[0]):
            etat["contenu"][source.nom] = contenu
        etat["a_refaire"] = ["dbt", "site"]
    etat["charge"][source.nom] = version
    ecrire_etat(etat)
    for ancien in source.ranger(version):
        ancien.unlink(missing_ok=True)
        log.write(f"ancien fichier supprimé : {ancien.name}\n")
    return True


def recalculer(etat: dict, log: TextIO) -> bool:
    """dbt, then the website, when something was loaded (now or at a failed run)."""
    etapes = {
        "dbt": ([str(DBT), "--no-version-check", "--no-use-colors", "build"], ROOT / "dbt"),
        "site": ([str(PYTHON), "analysis/construire_site.py"], ROOT),
    }
    for nom, (commande, dossier) in etapes.items():
        if nom not in etat["a_refaire"]:
            continue
        if run(commande, dossier, log):
            return False
        etat["a_refaire"].remove(nom)
        ecrire_etat(etat)
    return True


def mettre_a_jour(sources: list[Source], forcer: set[str], log: TextIO) -> bool:
    with base_reservee(log):
        etat = lire_etat()
        charges = [charger(s, etat, s.nom in forcer, log) for s in sources]
        return recalculer(etat, log) and all(charges)


def main() -> int:
    noms = [s.nom for s in SOURCES]
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default=",".join(noms), help="séparées par des virgules")
    ap.add_argument("--forcer", default="", help="sources à recharger même sans nouveauté")
    args = ap.parse_args()
    voulues, forcer = args.sources.split(","), {x for x in args.forcer.split(",") if x}
    if inconnues := (set(voulues) | forcer) - set(noms):
        ap.error(f"sources inconnues : {', '.join(sorted(inconnues))} (parmi {', '.join(noms)})")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    with open(LOG_DIR / f"mise_a_jour_{now:%Y-%m-%d}.log", "a", encoding="utf-8") as log:
        log.write(f"\n===== {now:%Y-%m-%d %H:%M:%S} mise à jour =====\n")
        try:
            ok = mettre_a_jour([s for s in SOURCES if s.nom in voulues], forcer, log)
        except TimeoutError as e:
            log.write(f"échec : {e}\n")
            ok = False
        log.write(f"===== fin {datetime.now():%H:%M:%S}, code {int(not ok)} =====\n")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
