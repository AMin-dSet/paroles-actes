"""Open the DuckDB web UI on data/warehouse.duckdb (read-only) to browse tables.

The UI runs locally (http://localhost:4213); its web assets are downloaded from
ui.duckdb.org, the data stays on this machine. Close it (Ctrl+C) before running
`make ingest` or `make build`: DuckDB lets only one process write to the file.

Usage:
  python analysis/explore_warehouse.py
"""

from __future__ import annotations

from pathlib import Path

import duckdb

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "warehouse.duckdb"


def main() -> int:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    con.sql("INSTALL ui")
    con.sql("LOAD ui")
    con.sql("CALL start_ui()")
    print("[ok] interface DuckDB ouverte : http://localhost:4213 (Ctrl+C pour fermer)")
    try:
        input("Appuyez sur Entrée pour fermer...\n")
    except (KeyboardInterrupt, EOFError):
        pass
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
