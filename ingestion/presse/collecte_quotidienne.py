"""Daily press collection, meant for a scheduled task: RSS feeds, then dbt.

Runs ingestion/presse/rss.py, then `dbt build` on the press models
(stg_presse__articles and everything downstream: name mentions...). Output of
both steps goes to data/logs/collecte_<date>.log (appended, one file per day).
Exit code 1 if a step failed.

Scheduled on Windows by scripts/planifier_collecte.ps1 (pythonw.exe: no window).

Usage:
  python ingestion/presse/collecte_quotidienne.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = ROOT / "data" / "logs"
BIN = ROOT / ".venv" / ("Scripts" if sys.platform == "win32" else "bin")
PYTHON = BIN / ("python.exe" if sys.platform == "win32" else "python")
DBT = BIN / ("dbt.exe" if sys.platform == "win32" else "dbt")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run(cmd: list[str], cwd: Path, log) -> int:
    log.write(f"\n$ {' '.join(cmd)}  (dans {cwd})\n")
    log.flush()
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        stdout=log,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"},
        creationflags=NO_WINDOW,
    )
    log.write(f"-> code {proc.returncode}\n")
    return proc.returncode


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    with open(LOG_DIR / f"collecte_{now:%Y-%m-%d}.log", "a", encoding="utf-8") as log:
        log.write(f"\n===== {now:%Y-%m-%d %H:%M:%S} collecte quotidienne =====\n")
        code_rss = run([str(PYTHON), "ingestion/presse/rss.py"], ROOT, log)
        code_dbt = run(
            [
                str(DBT),
                "--no-version-check",
                "--no-use-colors",
                "build",
                "-s",
                "stg_presse__articles+",
            ],
            ROOT / "dbt",
            log,
        )
        log.write(f"===== fin {datetime.now():%H:%M:%S} =====\n")
    return 1 if code_rss or code_dbt else 0


if __name__ == "__main__":
    sys.exit(main())
