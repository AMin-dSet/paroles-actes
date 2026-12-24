"""DILA collection, meant for a scheduled task: public speeches metadata, then dbt.

Asks the server when vp_discours.json was last published (headers only). When that
publication is already loaded, stops there: most runs last a second and do not touch
the warehouse. Otherwise downloads the file (242 MB), loads it with dila_discours.py
and runs `dbt build` on the DILA models and everything downstream. Output goes to
data/logs/collecte_dila_<date>.log (appended, one file per day). Exit code 1 if a step
failed; the publication is then tried again at the next run.

The task starts at logon and every 12 hours after (scripts/planifier_collecte.ps1,
pythonw.exe: no window), like the press collection; the two take turns on the warehouse
(ingestion/common/planifie.py). The last publication loaded is kept in
data/logs/derniere_publication_dila.txt.

The file is complete at each publication, so earlier ones downloaded by this script
(vp_discours_publie_*.json) are deleted once the new one is in; files from
`make discours` (vp_discours_<date>.json) are left alone.

Usage:
  python ingestion/discours/collecte_dila.py [--forcer]
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import TextIO

import requests
from dila_discours import RAW_DIR, URL, USER_AGENT, download

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from planifie import LOG_DIR, PYTHON, ROOT, base_reservee, dbt_build, run  # noqa: E402

ETAT = LOG_DIR / "derniere_publication_dila.txt"


def publication_en_ligne() -> datetime:
    """Publication time of the file on the DILA server (Last-Modified header)."""
    r = requests.head(URL, timeout=60, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    return parsedate_to_datetime(r.headers["Last-Modified"])


def derniere_publication(etat: Path = ETAT) -> datetime | None:
    """Last publication loaded, or None if unknown or unreadable."""
    try:
        return datetime.fromisoformat(etat.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def fichier(publication: datetime, dossier: Path = RAW_DIR) -> Path:
    return dossier / f"vp_discours_publie_{publication:%Y-%m-%d_%H%M}.json"


def perimes(actuel: Path) -> list[Path]:
    """Files of earlier publications downloaded by this script."""
    return sorted(p for p in actuel.parent.glob("vp_discours_publie_*.json") if p != actuel)


def collecter(log: TextIO, forcer: bool) -> int:
    en_ligne = publication_en_ligne()
    chargee = derniere_publication()
    if en_ligne == chargee and not forcer:
        log.write(f"rien de nouveau : publication du {chargee:%Y-%m-%d %H:%M} déjà chargée\n")
        return 0
    chemin = fichier(en_ligne)
    log.write(f"publication du {en_ligne:%Y-%m-%d %H:%M} → {chemin.name}\n")
    log.flush()
    download(chemin)
    with base_reservee(log):
        script = "ingestion/discours/dila_discours.py"
        if run([str(PYTHON), script, "--json", str(chemin)], ROOT, log):
            return 1
        if dbt_build(["stg_dila__discours+", "stg_dila__intervenants+"], log):
            return 1
    ETAT.write_text(en_ligne.isoformat(), encoding="utf-8")
    for ancien in perimes(chemin):
        ancien.unlink()
        log.write(f"ancien fichier supprimé : {ancien.name}\n")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forcer", action="store_true", help="recharge même sans nouveauté")
    args = ap.parse_args()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    with open(LOG_DIR / f"collecte_dila_{now:%Y-%m-%d}.log", "a", encoding="utf-8") as log:
        log.write(f"\n===== {now:%Y-%m-%d %H:%M:%S} collecte DILA =====\n")
        try:
            code = collecter(log, args.forcer)
        except (requests.RequestException, OSError, KeyError, ValueError) as e:
            log.write(f"échec : {type(e).__name__} : {e}\n")
            code = 1
        log.write(f"===== fin {datetime.now():%H:%M:%S}, code {code} =====\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
