"""Open the DuckDB web UI on a snapshot of data/warehouse.duckdb to browse tables.

DuckDB lets only one process open a database file while another writes to it.
To keep the UI open while collectors and dbt write to the warehouse, the UI
works on a copy taken at launch (data/warehouse_explore.duckdb, git-ignored).
Relaunch to see newer data.

The UI runs locally (http://localhost:4213); its web assets are downloaded from
ui.duckdb.org, the data stays on this machine.

Usage:
  python analysis/explore_warehouse.py
"""

from __future__ import annotations

import shutil
from pathlib import Path

import duckdb

DATA = Path(__file__).resolve().parents[1] / "data"
DB_PATH = DATA / "warehouse.duckdb"
SNAPSHOT = DATA / "warehouse_explore.duckdb"


def main() -> int:
    for suffix in ("", ".wal"):
        src = DB_PATH.with_name(DB_PATH.name + suffix)
        dst = SNAPSHOT.with_name(SNAPSHOT.name + suffix)
        dst.unlink(missing_ok=True)
        if src.exists():
            shutil.copy2(src, dst)
    # In-memory main connection: the UI must create its own state database
    # (_duckdb_ui, saved notebooks), which a read-only connection cannot do.
    # The snapshot is attached read-only under the name "warehouse": views built
    # by dbt refer to that catalog name.
    con = duckdb.connect()
    con.sql(f"ATTACH '{SNAPSHOT.as_posix()}' AS warehouse (READ_ONLY)")
    con.sql("USE warehouse")
    con.sql("INSTALL ui")
    con.sql("LOAD ui")
    con.sql("CALL start_ui()")
    print("[ok] interface DuckDB ouverte : http://localhost:4213")
    print("     instantané de la base pris maintenant : relancer pour voir les nouvelles données")
    try:
        input("Appuyez sur Entrée pour fermer...\n")
    except (KeyboardInterrupt, EOFError):
        pass
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
