"""Daily story counts from Media Cloud (counts only: no text, no story list).

For each expression and each media of dbt/seeds/medias.csv that has a
mediacloud_source_id (plus the "France - National" collection), asks the
Media Cloud search API for the number of stories per day matching the
expression, together with the total number of stories of that media that day
(the denominator: Media Cloud's coverage varies a lot between media).

Pitfall handled here: Media Cloud's full-text index does not split French
elisions and treats ' and ’ differently, so "Assemblée nationale" misses
"l'Assemblée nationale" (301 vs ~9 200 stories over 3 months in a test on
2026-12-02). Each expression is expanded with its elided forms.

Output:
  - data/raw/mediacloud/<date>/comptages_<HHMMSS>.parquet (never modified)
  - table raw_mediacloud_comptages in data/warehouse.duckdb (rebuilt from all files)

Usage:
  python ingestion/presse/mediacloud.py --expression "Assemblée nationale" \
      --debut 2025-12-01 --fin 2026-11-30 [--media lemonde,lefigaro] [--sans-collection]
The API is rate limited (about one request every 20 to 30 s): one expression
over the 29 media takes about 15 minutes.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from env import get_key  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "dbt" / "seeds" / "medias.csv"
RAW_DIR = ROOT / "data" / "raw" / "mediacloud"
DB_PATH = ROOT / "data" / "warehouse.duckdb"

API = "https://search.mediacloud.org/api/"
PLATFORM = "onlinenews-mediacloud"
COLLECTION_FRANCE = 34412146  # "France - National" (343 sources on 2026-12-02)
PAUSE_S = 10.0
BACKOFF_S = (20, 40, 80, 160, 320)

VOYELLES = tuple("aàâäeéèêëiîïoôöuùûüyhœæ")
ELISIONS = ("l", "d", "qu")
APOSTROPHES = ("'", "’")


def variantes(expression: str) -> list[str]:
    """The expression and its elided forms (l', d', qu' with both apostrophes)."""
    expr = " ".join(expression.split())
    forms = [expr]
    if expr.lower().startswith(VOYELLES):
        forms += [f"{e}{a}{expr}" for e in ELISIONS for a in APOSTROPHES]
    return forms


def requete(expression: str) -> str:
    return " OR ".join(f'"{f}"' for f in variantes(expression))


class Client:
    def __init__(self, key: str):
        self.session = requests.Session()
        self.session.headers.update({"Authorization": f"Token {key}", "Accept": "application/json"})
        self.last = 0.0

    def get(self, endpoint: str, params: dict) -> dict:
        for wait in (0, *BACKOFF_S):
            time.sleep(max(wait, PAUSE_S - (time.monotonic() - self.last)))
            self.last = time.monotonic()
            r = self.session.get(API + endpoint, params=params, timeout=180)
            if r.status_code != 429:
                r.raise_for_status()
                return r.json()
        r.raise_for_status()
        return {}


def load_media(only: set[str] | None) -> list[dict]:
    with open(SEED, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["mediacloud_source_id"]]
    return [r for r in rows if not only or r["media_id"] in only]


def comptages(client: Client, q: str, debut: str, fin: str, perimetre: dict) -> list[dict]:
    data = client.get(
        "search/count-over-time",
        {"q": q, "start": debut, "end": fin, "platform": PLATFORM, **perimetre},
    )
    return data.get("count_over_time", {}).get("counts", [])


def rebuild_table(db: Path) -> None:
    con = duckdb.connect(str(db))
    glob = (RAW_DIR / "*" / "comptages_*.parquet").as_posix()
    con.execute(
        "CREATE OR REPLACE TABLE raw_mediacloud_comptages AS "
        f"SELECT * FROM read_parquet('{glob}', union_by_name = true)"
    )
    n = con.execute("SELECT count(*) FROM raw_mediacloud_comptages").fetchone()[0]
    con.close()
    print(f"[ok] base : {n} lignes dans raw_mediacloud_comptages")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--expression", action="append", required=True)
    ap.add_argument("--debut", required=True, help="AAAA-MM-JJ")
    ap.add_argument("--fin", required=True, help="AAAA-MM-JJ (inclus)")
    ap.add_argument("--media", help="identifiants séparés par des virgules")
    ap.add_argument("--sans-collection", action="store_true")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()

    client = Client(get_key("MEDIACLOUD_API_KEY"))
    only = set(args.media.split(",")) if args.media else None
    perimetres = [(m["media_id"], {"ss": m["mediacloud_source_id"]}) for m in load_media(only)]
    if not args.sans_collection:
        perimetres.append(("collection_france_national", {"cs": COLLECTION_FRANCE}))

    collected_at = datetime.now(UTC).replace(microsecond=0)
    rows = []
    for expression in args.expression:
        q = requete(expression)
        print(f"== {expression}  ->  {q}")
        for perimetre, params in perimetres:
            try:
                counts = comptages(client, q, args.debut, args.fin, params)
            except requests.RequestException as exc:
                print(f"[ERR] {perimetre:<28} {str(exc)[:100]}")
                continue
            for c in counts:
                rows.append(
                    {
                        "expression": expression,
                        "requete": q,
                        "perimetre": perimetre,
                        "jour": c["date"],
                        "n_articles": c["count"],
                        "n_articles_total": c["total_count"],
                        "date_collecte": collected_at,
                    }
                )
            n, tot = sum(c["count"] for c in counts), sum(c["total_count"] for c in counts)
            print(f"[ok ] {perimetre:<28} {n:>7} / {tot:>8} articles", flush=True)

    if not rows:
        print("[ERR] aucun comptage")
        return 1
    out_dir = RAW_DIR / collected_at.strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df["jour"] = pd.to_datetime(df["jour"]).dt.date
    con = duckdb.connect()
    con.register("df", df)
    out = out_dir / f"comptages_{collected_at.strftime('%H%M%S')}.parquet"
    con.execute(f"COPY df TO '{out.as_posix()}'")
    con.close()
    print(f"[ok] {len(rows)} lignes -> {out}")
    rebuild_table(args.db)
    return 0


if __name__ == "__main__":
    sys.exit(main())
