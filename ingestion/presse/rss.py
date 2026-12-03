"""Collect RSS feeds of French media (metadata only) into Parquet and DuckDB.

Reads the feeds of dbt/seeds/flux_rss.csv (statut = ok) whose media is
collectable (dbt/seeds/medias.csv, statut_collecte = ok, or ok_derogation:
collected by explicit user decision despite an opt-out signal), fetches each feed
once, and stores:
  - data/raw/presse/rss/<date>/articles_<HHMMSS>.parquet : one row per feed item
    (title, link, publisher summary, dates, categories), never modified
  - data/raw/presse/rss/<date>/flux_<HHMMSS>.parquet : one row per feed
    (HTTP status, number of items, error) for traceability
then rebuilds raw_presse_rss_articles and raw_presse_rss_flux in
data/warehouse.duckdb from all Parquet files. Deduplication happens in dbt.

Only what publishers syndicate is kept (title, summary, link): no article body.
Feeds keep only their last 10 to 250 items, so run this at least once a day.

Usage:
  python ingestion/presse/rss.py
  python ingestion/presse/rss.py --media lemonde,liberation
"""

from __future__ import annotations

import argparse
import csv
import html
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import feedparser
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
SEED_MEDIAS = ROOT / "dbt" / "seeds" / "medias.csv"
SEED_FLUX = ROOT / "dbt" / "seeds" / "flux_rss.csv"
RAW_DIR = ROOT / "data" / "raw" / "presse" / "rss"
DB_PATH = ROOT / "data" / "warehouse.duckdb"

# Generic, honest client name (no personal data); sites can identify and block it.
USER_AGENT = "paroles-actes/0.1 (+https://github.com/AMin-dSet/paroles-actes)"
TIMEOUT = 30
PAUSE_S = 1.0  # be polite between requests

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")


def clean_text(value: str | None) -> str | None:
    """Strip HTML tags and entities, collapse whitespace."""
    if not value:
        return None
    text = SPACE_RE.sub(" ", html.unescape(TAG_RE.sub(" ", value))).strip()
    return text or None


def to_datetime(struct) -> datetime | None:
    """feedparser gives time.struct_time in UTC."""
    if not struct:
        return None
    return datetime(*struct[:6], tzinfo=UTC)


def load_feeds(only: set[str] | None) -> list[dict]:
    with open(SEED_MEDIAS, encoding="utf-8") as f:
        ok_media = {
            r["media_id"]
            for r in csv.DictReader(f)
            if r["statut_collecte"] in ("ok", "ok_derogation")
        }
    with open(SEED_FLUX, encoding="utf-8") as f:
        feeds = [r for r in csv.DictReader(f) if r["statut"] == "ok" and r["media_id"] in ok_media]
    return [r for r in feeds if not only or r["media_id"] in only]


def fetch(media: dict, collected_at: datetime) -> tuple[list[dict], dict]:
    status = {
        "media_id": media["media_id"],
        "flux_rss": media["flux_rss"],
        "date_collecte": collected_at,
        "http_status": None,
        "n_items": 0,
        "erreur": None,
    }
    try:
        resp = requests.get(media["flux_rss"], headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        status["http_status"] = resp.status_code
        resp.raise_for_status()
    except requests.RequestException as exc:
        status["erreur"] = str(exc)[:500]
        return [], status

    parsed = feedparser.parse(resp.content)
    if parsed.bozo and not parsed.entries:
        status["erreur"] = f"flux illisible : {parsed.bozo_exception}"[:500]
        return [], status

    items = []
    for e in parsed.entries:
        items.append(
            {
                "media_id": media["media_id"],
                "flux_rss": media["flux_rss"],
                "date_collecte": collected_at,
                "item_id": e.get("id") or e.get("link"),
                "url": e.get("link"),
                "titre": clean_text(e.get("title")),
                "resume": clean_text(e.get("summary")),
                "auteur": clean_text(e.get("author")),
                "categories": "|".join(
                    t for t in (clean_text(x.get("term")) for x in e.get("tags", [])) if t
                )
                or None,
                "date_publication": to_datetime(e.get("published_parsed")),
                "date_maj": to_datetime(e.get("updated_parsed")),
            }
        )
    status["n_items"] = len(items)
    return items, status


def rebuild_tables(db: Path) -> None:
    con = duckdb.connect(str(db))
    glob = (RAW_DIR / "*" / "{}_*.parquet").as_posix()
    con.execute(
        "CREATE OR REPLACE TABLE raw_presse_rss_articles AS "
        f"SELECT * FROM read_parquet('{glob.format('articles')}', union_by_name = true)"
    )
    con.execute(
        "CREATE OR REPLACE TABLE raw_presse_rss_flux AS "
        f"SELECT * FROM read_parquet('{glob.format('flux')}', union_by_name = true)"
    )
    n_art, n_runs = con.execute(
        "SELECT count(*), count(DISTINCT date_collecte) FROM raw_presse_rss_articles"
    ).fetchone()
    con.close()
    print(f"[ok] base : {n_art} lignes d'articles sur {n_runs} collecte(s)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--media", help="liste d'identifiants séparés par des virgules")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()

    only = set(args.media.split(",")) if args.media else None
    feeds = load_feeds(only)
    collected_at = datetime.now(UTC).replace(microsecond=0)

    all_items, statuses = [], []
    for i, media in enumerate(feeds):
        if i:
            time.sleep(PAUSE_S)
        items, status = fetch(media, collected_at)
        all_items.extend(items)
        statuses.append(status)
        flag = "ok " if not status["erreur"] else "ERR"
        print(
            f"[{flag}] {media['media_id']:<18} {media['rubrique']:<14} {status['n_items']:>4} art."
            + (f"  ({status['erreur'][:80]})" if status["erreur"] else "")
        )

    out_dir = RAW_DIR / collected_at.strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = collected_at.strftime("%H%M%S")
    con = duckdb.connect()
    df_items = pd.DataFrame(all_items)
    con.register("df_items", df_items)
    con.register("df_status", pd.DataFrame(statuses))
    if not df_items.empty:
        con.execute(f"COPY df_items TO '{(out_dir / f'articles_{stamp}.parquet').as_posix()}'")
    con.execute(f"COPY df_status TO '{(out_dir / f'flux_{stamp}.parquet').as_posix()}'")
    con.close()
    n_err = sum(1 for s in statuses if s["erreur"])
    print(f"[ok] {len(all_items)} articles de {len(feeds) - n_err}/{len(feeds)} flux → {out_dir}")

    rebuild_tables(args.db)
    return 1 if n_err == len(feeds) else 0


if __name__ == "__main__":
    sys.exit(main())
