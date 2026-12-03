"""Collect public metadata of YouTube channels and videos (YouTube Data API v3).

Channels are listed in dbt/seeds/chaines_youtube.csv (statut_collecte = ok).
Collection is incremental: for a channel already in the warehouse, only videos published
since its latest known video minus RAFRAICHIR_JOURS days are read again (their counts
are refreshed); a new channel, or --complet, reads everything since --depuis. Each run
stores:
  - data/raw/influence/youtube/<date>/chaines_<HHMMSS>.parquet : one row per channel
    (name, description, subscribers, views, number of videos)
  - data/raw/influence/youtube/<date>/videos_<HHMMSS>.parquet : one row per video
    published since --depuis (title, description, duration, tags, views, likes,
    number of comments, paid product placement flag, live flag)
  - data/raw/influence/youtube/<date>/collectes_<HHMMSS>.parquet : one row per channel
    and run (number of videos, API units used, error) for traceability
then rebuilds raw_youtube_chaines, raw_youtube_videos and raw_youtube_collectes in
data/warehouse.duckdb from all Parquet files. Deduplication happens in dbt.

Only the official API, only what channels publish: no comments, no viewer data,
no transcripts. Quota: 10,000 units per day and per key; a channel costs about
1 unit per 50 videos for the list plus 1 per 50 for the details.

Usage:
  python ingestion/influence/youtube.py --resoudre    # fill chaine_id, handle, nom in the seed
  python ingestion/influence/youtube.py               # collect (incremental)
  python ingestion/influence/youtube.py --complet     # re-read everything since --depuis
  python ingestion/influence/youtube.py --chaines UCxxx,UCyyy --depuis 2025-01-01

Approach adapted from Data For Good's Observatoire des pratiques d'influence
(MIT): uploads playlist, then video details by batches of 50.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import unquote, urlparse

import duckdb
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from env import get_key  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "dbt" / "seeds" / "chaines_youtube.csv"
RAW_DIR = ROOT / "data" / "raw" / "influence" / "youtube"
DB_PATH = ROOT / "data" / "warehouse.duckdb"

API = "https://www.googleapis.com/youtube/v3"
TIMEOUT = 30
# Start of the 2024 snap legislative campaign (dissolution): covers the whole 17th legislature.
DEPUIS_DEFAUT = date(2024, 6, 9)
# Incremental runs re-read the last 30 days of each channel to refresh view counts.
RAFRAICHIR_JOURS = 30
# Shorts last at most 3 minutes (since October 2024); the API does not flag them.
DUREE_COURT_S = 180

DUREE_RE = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")
CHAINE_ID_RE = re.compile(r"^UC[\w-]{22}$")


class QuotaEpuise(Exception):
    pass


# --- pure helpers (tested) -------------------------------------------------------------


def parse_entree(value: str) -> tuple[str | None, str | None]:
    """Channel URL, @handle or UC id -> (chaine_id, handle). Handle keeps its '@'."""
    value = unquote(value.strip())
    if value.startswith("http"):
        parts = [p for p in urlparse(value).path.split("/") if p]
        if len(parts) >= 2 and parts[0] == "channel":
            value = parts[1]
        elif parts and parts[0].startswith("@"):
            value = parts[0]
        else:
            return None, None
    if CHAINE_ID_RE.match(value):
        return value, None
    if value.startswith("@") and len(value) > 1:
        return None, value
    return None, None


def duree_secondes(iso: str | None) -> int | None:
    """ISO 8601 duration of the API (PT1H2M3S, P1DT2H, P0D) -> seconds."""
    if not iso:
        return None
    m = DUREE_RE.match(iso)
    if not m:
        return None
    d, h, mi, s = (int(x) if x else 0 for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + s


def to_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def sujets(item: dict) -> str | None:
    """topicCategories are Wikipedia URLs: keep the article names."""
    urls = item.get("topicDetails", {}).get("topicCategories", [])
    return "|".join(unquote(u.rsplit("/", 1)[-1]) for u in urls) or None


def ids_recents(items: list[dict], depuis: datetime) -> tuple[list[str], bool]:
    """Video ids of a playlist page published since `depuis`, and whether to keep paging.

    The uploads playlist is mostly newest first, but premieres and scheduled videos
    can be out of order: stop only when a whole page is older than `depuis`.
    Private or deleted videos have no videoPublishedAt and are skipped.
    """
    ids, any_recent = [], False
    for it in items:
        published = to_datetime(it.get("contentDetails", {}).get("videoPublishedAt"))
        if published is None:
            continue
        if published >= depuis:
            ids.append(it["contentDetails"]["videoId"])
            any_recent = True
    return ids, any_recent


def debut_chaine(depuis: datetime, derniere_connue: datetime | None, complet: bool) -> datetime:
    """Start of the window for one channel: incremental unless new or --complet."""
    if complet or derniere_connue is None:
        return depuis
    return max(depuis, derniere_connue - timedelta(days=RAFRAICHIR_JOURS))


def ligne_video(item: dict, collected_at: datetime) -> dict:
    sn = item.get("snippet", {})
    st = item.get("statistics", {})
    cd = item.get("contentDetails", {})
    duree = duree_secondes(cd.get("duration"))
    return {
        "video_id": item["id"],
        "chaine_id": sn.get("channelId"),
        "date_collecte": collected_at,
        "titre": sn.get("title"),
        "description": sn.get("description") or None,
        "date_publication": to_datetime(sn.get("publishedAt")),
        "duree_s": duree,
        "format_court": duree is not None and duree <= DUREE_COURT_S,
        "direct": "liveStreamingDetails" in item,
        "tags": "|".join(sn.get("tags", [])) or None,
        "categorie_youtube": sn.get("categoryId"),
        "langue": sn.get("defaultLanguage"),
        "langue_audio": sn.get("defaultAudioLanguage"),
        "sujets": sujets(item),
        "vues": int(st["viewCount"]) if "viewCount" in st else None,
        "likes": int(st["likeCount"]) if "likeCount" in st else None,
        "nb_commentaires": int(st["commentCount"]) if "commentCount" in st else None,
        "placement_produit": item.get("paidProductPlacementDetails", {}).get(
            "hasPaidProductPlacement"
        ),
    }


def ligne_chaine(item: dict, collected_at: datetime) -> dict:
    sn = item.get("snippet", {})
    st = item.get("statistics", {})
    return {
        "chaine_id": item["id"],
        "date_collecte": collected_at,
        "handle": sn.get("customUrl"),
        "nom": sn.get("title"),
        "description": sn.get("description") or None,
        "pays": sn.get("country"),
        "date_creation": to_datetime(sn.get("publishedAt")),
        "abonnes": None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0)),
        "vues": int(st.get("viewCount", 0)),
        "nb_videos": int(st.get("videoCount", 0)),
        "sujets": sujets(item),
        "playlist_uploads": item.get("contentDetails", {})
        .get("relatedPlaylists", {})
        .get("uploads"),
    }


# --- API client ------------------------------------------------------------------------


class Client:
    def __init__(self, key: str):
        self.key = key
        self.session = requests.Session()
        self.unites = 0  # every call used here costs 1 unit

    def get(self, endpoint: str, **params) -> dict:
        self.unites += 1
        resp = self.session.get(
            f"{API}/{endpoint}", params={**params, "key": self.key}, timeout=TIMEOUT
        )
        if resp.status_code == 403 and "quota" in resp.text.lower():
            raise QuotaEpuise(resp.json().get("error", {}).get("message", "quota épuisé"))
        if resp.status_code == 404:
            return {"items": []}
        resp.raise_for_status()
        return resp.json()

    def chaines(self, ids: list[str]) -> list[dict]:
        out = []
        for i in range(0, len(ids), 50):
            out += self.get(
                "channels",
                part="snippet,statistics,contentDetails,topicDetails",
                id=",".join(ids[i : i + 50]),
                maxResults=50,
            ).get("items", [])
        return out

    def chaine_par_handle(self, handle: str) -> dict | None:
        items = self.get("channels", part="snippet", forHandle=handle).get("items", [])
        return items[0] if items else None

    def ids_videos(self, playlist: str, depuis: datetime) -> list[str]:
        ids, token = [], None
        while True:
            params = {"part": "contentDetails", "playlistId": playlist, "maxResults": 50}
            if token:
                params["pageToken"] = token
            page = self.get("playlistItems", **params)
            kept, keep_going = ids_recents(page.get("items", []), depuis)
            ids += kept
            token = page.get("nextPageToken")
            if not token or not keep_going:
                return ids

    def videos(self, ids: list[str]) -> list[dict]:
        out = []
        for i in range(0, len(ids), 50):
            out += self.get(
                "videos",
                part="snippet,statistics,contentDetails,topicDetails,"
                "paidProductPlacementDetails,liveStreamingDetails",
                id=",".join(ids[i : i + 50]),
                maxResults=50,
            ).get("items", [])
        return out


# --- seed --------------------------------------------------------------------------------


def lire_seed() -> tuple[list[str], list[dict]]:
    with open(SEED, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def resoudre(client: Client) -> int:
    """Fill chaine_id, handle and nom in the seed from the url column."""
    fields, rows = lire_seed()
    for r in rows:
        if r["chaine_id"] and r["nom"]:
            continue
        chaine_id, handle = parse_entree(r["chaine_id"] or r["url"])
        item = None
        if chaine_id:
            found = client.chaines([chaine_id])
            item = found[0] if found else None
        elif handle:
            item = client.chaine_par_handle(handle)
        if not item:
            print(f"[ERR] introuvable : {r['url']}")
            continue
        r["chaine_id"] = item["id"]
        r["handle"] = item["snippet"].get("customUrl", "")
        r["nom"] = item["snippet"]["title"].strip()
        print(f"[ok ] {r['chaine_id']}  {r['handle']:<28} {r['nom']}")
    with open(SEED, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"[ok] seed mis à jour ({client.unites} unités de quota)")
    return 0


# --- collection --------------------------------------------------------------------------


def rebuild_tables(db: Path) -> None:
    con = duckdb.connect(str(db))
    glob = (RAW_DIR / "*" / "{}_*.parquet").as_posix()
    for name in ("chaines", "videos", "collectes"):
        con.execute(
            f"CREATE OR REPLACE TABLE raw_youtube_{name} AS "
            f"SELECT * FROM read_parquet('{glob.format(name)}', union_by_name = true)"
        )
    n_vid, n_runs = con.execute(
        "SELECT count(*), count(DISTINCT date_collecte) FROM raw_youtube_videos"
    ).fetchone()
    con.close()
    print(f"[ok] base : {n_vid} lignes de vidéos sur {n_runs} collecte(s)")


def dernieres_publications(db: Path) -> dict[str, datetime]:
    """Latest known video publication date per channel, from the warehouse."""
    if not db.exists():
        return {}
    con = duckdb.connect(str(db), read_only=True)
    try:
        rows = con.execute(
            "SELECT chaine_id, max(date_publication) FROM raw_youtube_videos GROUP BY 1"
        ).fetchall()
    except duckdb.CatalogException:
        rows = []
    con.close()
    return {cid: d.astimezone(UTC) if d.tzinfo else d.replace(tzinfo=UTC) for cid, d in rows}


def collecter(
    client: Client, ids: list[str], depuis: datetime, db: Path, complet: bool = False
) -> int:
    collected_at = datetime.now(UTC).replace(microsecond=0)
    connues = {} if complet else dernieres_publications(db)
    chaines, videos, statuts = [], [], []
    quota_epuise = False
    try:
        items = client.chaines(ids)
    except QuotaEpuise as exc:
        print(f"[ERR] quota épuisé : {exc}")
        return 1
    found = {it["id"]: it for it in items}

    for chaine_id in ids:
        debut = debut_chaine(depuis, connues.get(chaine_id), complet)
        statut = {
            "chaine_id": chaine_id,
            "date_collecte": collected_at,
            "depuis": debut,
            "n_videos": 0,
            "unites": 0,
            "erreur": None,
        }
        statuts.append(statut)
        item = found.get(chaine_id)
        if item is None:
            statut["erreur"] = "chaîne introuvable (supprimée, privée ou identifiant faux)"
        elif quota_epuise:
            statut["erreur"] = "non collectée : quota épuisé"
        else:
            chaines.append(ligne_chaine(item, collected_at))
            before = client.unites
            try:
                playlist = chaines[-1]["playlist_uploads"]
                vids = client.videos(client.ids_videos(playlist, debut)) if playlist else []
                videos += [ligne_video(v, collected_at) for v in vids]
                statut["n_videos"] = len(vids)
            except QuotaEpuise as exc:
                quota_epuise = True
                statut["erreur"] = f"quota épuisé : {exc}"[:500]
            except requests.RequestException as exc:
                statut["erreur"] = str(exc)[:500]
            statut["unites"] = client.unites - before
        flag = "ok " if not statut["erreur"] else "ERR"
        nom = found[chaine_id]["snippet"]["title"] if chaine_id in found else chaine_id
        print(
            f"[{flag}] {nom[:40]:<40} {statut['n_videos']:>5} vidéos"
            + (f"  ({statut['erreur'][:80]})" if statut["erreur"] else "")
        )

    out_dir = RAW_DIR / collected_at.strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = collected_at.strftime("%H%M%S")
    con = duckdb.connect()
    for name, data in (("chaines", chaines), ("videos", videos), ("collectes", statuts)):
        if data:
            df = pd.DataFrame(data)
            con.register("df", df)
            con.execute(f"COPY df TO '{(out_dir / f'{name}_{stamp}.parquet').as_posix()}'")
            con.unregister("df")
    con.close()
    n_err = sum(1 for s in statuts if s["erreur"])
    print(
        f"[ok] {len(videos)} vidéos de {len(ids) - n_err}/{len(ids)} chaînes → {out_dir} "
        f"({client.unites} unités de quota)"
    )
    rebuild_tables(db)
    return 1 if n_err == len(ids) else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--resoudre", action="store_true", help="compléter chaine_id/handle/nom")
    ap.add_argument("--chaines", help="identifiants UC… séparés par des virgules")
    ap.add_argument("--depuis", type=date.fromisoformat, default=DEPUIS_DEFAUT)
    ap.add_argument("--complet", action="store_true", help="tout relire depuis --depuis")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()

    client = Client(get_key("YOUTUBE_API_KEY"))
    if args.resoudre:
        return resoudre(client)

    _, rows = lire_seed()
    missing = [r["url"] for r in rows if r["statut_collecte"] == "ok" and not r["chaine_id"]]
    if missing:
        print(f"[!] {len(missing)} chaîne(s) sans chaine_id : lancer d'abord --resoudre")
    ids = [r["chaine_id"] for r in rows if r["statut_collecte"] == "ok" and r["chaine_id"]]
    if args.chaines:
        ids = [i for i in ids if i in set(args.chaines.split(","))]
    if not ids:
        print("[ERR] aucune chaîne à collecter")
        return 1
    depuis = datetime(args.depuis.year, args.depuis.month, args.depuis.day, tzinfo=UTC)
    return collecter(client, ids, depuis, args.db, args.complet)


if __name__ == "__main__":
    sys.exit(main())
