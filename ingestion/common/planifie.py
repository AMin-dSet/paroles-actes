"""Shared by the scheduled collections (press, DILA): run a step into a log, and take
turns on the warehouse.

DuckDB accepts one writer at a time and both tasks start at logon: the second one
waits for the first (`base_reservee`) instead of failing on the locked file. The lock
is held on data/logs/collecte.lock by the operating system, which releases it if the
process dies. Commands run by hand (make build...) do not take it.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TextIO

ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = ROOT / "data" / "logs"
BIN = ROOT / ".venv" / ("Scripts" if sys.platform == "win32" else "bin")
PYTHON = BIN / ("python.exe" if sys.platform == "win32" else "python")
DBT = BIN / ("dbt.exe" if sys.platform == "win32" else "dbt")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
VERROU = LOG_DIR / "collecte.lock"
ATTENTE_MAX = 60 * 60  # seconds; a collection takes 8 to 16 minutes, mostly dbt


def run(cmd: list[str], cwd: Path, log: TextIO) -> int:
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
    log.flush()
    return proc.returncode


def dbt_build(selection: list[str], log: TextIO) -> int:
    """dbt build of the selected models and everything the selection asks for."""
    cmd = [str(DBT), "--no-version-check", "--no-use-colors", "build", "-s", *selection]
    return run(cmd, ROOT / "dbt", log)


def _verrouiller(f: TextIO) -> bool:
    """Try to lock the file; False when another process holds it."""
    try:
        if sys.platform == "win32":
            import msvcrt

            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


@contextmanager
def base_reservee(
    log: TextIO, verrou: Path = VERROU, attente_max: float = ATTENTE_MAX, pause: float = 10
) -> Iterator[None]:
    """Hold the warehouse for this collection, after waiting for the other one.

    Raises TimeoutError when the other collection still runs after attente_max seconds.
    """
    verrou.parent.mkdir(parents=True, exist_ok=True)
    debut = time.monotonic()
    with open(verrou, "a+", encoding="utf-8") as f:
        annonce = False
        while not _verrouiller(f):
            if time.monotonic() - debut >= attente_max:
                raise TimeoutError(f"base occupée par l'autre collecte depuis {attente_max:g} s")
            if not annonce:
                log.write("base occupée par l'autre collecte : attente\n")
                log.flush()
                annonce = True
            time.sleep(pause)
        if annonce:
            log.write(f"base libre après {time.monotonic() - debut:.0f} s\n")
        yield  # closing the file releases the lock
