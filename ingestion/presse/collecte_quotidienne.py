"""Press collection, meant for a scheduled task: RSS feeds, then dbt.

Runs ingestion/presse/rss.py, then `dbt build` on the press models
(stg_presse__articles and everything downstream: name mentions...). Output of
both steps goes to data/logs/collecte_<date>.log (appended, one file per day).
Exit code 1 if a step failed.

The task starts at logon and every 12 hours after (scripts/planifier_collecte.ps1,
pythonw.exe: no window). A run within --min-heures (6 by default) of the last
successful collection is skipped, so that several logons in a day do not
collect several times; --forcer collects anyway. The time of the last successful
collection is kept in data/logs/derniere_collecte.txt. The DILA collection
(ingestion/discours/collecte_dila.py) starts at the same moments: the two take
turns on the warehouse (ingestion/common/planifie.py).

Usage:
  python ingestion/presse/collecte_quotidienne.py [--min-heures 6] [--forcer]
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from planifie import LOG_DIR, PYTHON, ROOT, base_reservee, dbt_build, run  # noqa: E402

ETAT = LOG_DIR / "derniere_collecte.txt"


def derniere_collecte(etat: Path = ETAT) -> datetime | None:
    """Time of the last successful collection, or None if unknown or unreadable."""
    try:
        return datetime.fromisoformat(etat.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def doit_collecter(derniere: datetime | None, maintenant: datetime, min_heures: float) -> bool:
    """Collect unless the last successful collection is less than min_heures old."""
    return derniere is None or maintenant - derniere >= timedelta(hours=min_heures)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-heures", type=float, default=6.0)
    ap.add_argument("--forcer", action="store_true")
    args = ap.parse_args()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    with open(LOG_DIR / f"collecte_{now:%Y-%m-%d}.log", "a", encoding="utf-8") as log:
        derniere = derniere_collecte()
        if not args.forcer and not doit_collecter(derniere, now, args.min_heures):
            log.write(
                f"\n===== {now:%Y-%m-%d %H:%M:%S} collecte ignorée : dernière le "
                f"{derniere:%Y-%m-%d %H:%M}, moins de {args.min_heures:g} h =====\n"
            )
            return 0
        log.write(f"\n===== {now:%Y-%m-%d %H:%M:%S} collecte =====\n")
        try:
            with base_reservee(log):
                code_rss = run([str(PYTHON), "ingestion/presse/rss.py"], ROOT, log)
                if code_rss == 0:
                    ETAT.write_text(now.isoformat(timespec="seconds"), encoding="utf-8")
                code_dbt = dbt_build(["stg_presse__articles+"], log)
        except TimeoutError as e:
            log.write(f"échec : {e}\n")
            return 1
        log.write(f"===== fin {datetime.now():%H:%M:%S} =====\n")
    return 1 if code_rss or code_dbt else 0


if __name__ == "__main__":
    sys.exit(main())
