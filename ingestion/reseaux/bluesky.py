"""Public Bluesky posts of the followed accounts (seed dbt/seeds/comptes_bluesky.csv).

For each account with statut_collecte = ok, reads its whole author feed from the
public AppView (app.bsky.feed.getAuthorFeed, filter posts_with_replies, no
authentication: the endpoint Bluesky asks developers to use for public web use)
and keeps only the posts written by the account (reposts are other people's
content; a pinned post is kept once).

Storage keeps ONE current snapshot per account, rewritten at each run:
  - data/raw/reseaux/bluesky/posts/<did>.parquet : one row per post of the account
  - data/raw/reseaux/bluesky/collectes/<date>_<HHMMSS>.parquet : one row per account
    and run (handle, display name, followers, account creation date, number of posts
    collected, error), no post content
A post deleted by its author therefore disappears from our files at the next run
(Bluesky developer guidelines: "All services must have a method for deleting content
a user has requested to be deleted"). So do all the posts of an account that is
deleted or deactivated, or that leaves the seed (statut_collecte other than ok).
On a network or server error the previous snapshot is kept.

Then rebuilds raw_bluesky_posts and raw_bluesky_collectes in data/warehouse.duckdb.

Usage:
  python ingestion/reseaux/bluesky.py [--comptes did1,did2] [--pause 0.2]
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

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "dbt" / "seeds" / "comptes_bluesky.csv"
RAW_DIR = ROOT / "data" / "raw" / "reseaux" / "bluesky"
DB_PATH = ROOT / "data" / "warehouse.duckdb"

APPVIEW = "https://public.api.bsky.app/xrpc"
USER_AGENT = "paroles-actes/0.1 (+https://github.com/AMin-dSet/paroles-actes)"
TIMEOUT = 30
# Errors meaning the account's content is no longer public: its snapshot is deleted.
COMPTE_INDISPONIBLE = {"AccountDeactivated", "AccountTakedown", "ActorNotFound"}


class CompteIndisponible(Exception):
    pass


# --- pure helpers (tested) -------------------------------------------------------------


def nom_fichier(did: str) -> str:
    """did:plc:abc -> did_plc_abc (no colon in Windows file names)."""
    return did.replace(":", "_")


def ligne_post(item: dict, did: str, collected_at: datetime) -> dict | None:
    """One row per post written by the account; None for a repost or someone else's post."""
    reason = (item.get("reason") or {}).get("$type", "")
    post = item.get("post") or {}
    if reason.endswith("#reasonRepost") or (post.get("author") or {}).get("did") != did:
        return None
    rec = post.get("record") or {}
    reply = rec.get("reply") or {}
    embed = rec.get("embed") or {}
    # a quote with media nests the quoted record one level down
    cite = embed.get("record") or {}
    if "record" in cite:
        cite = cite["record"]
    externe = (embed.get("external") or {}).get("uri")
    return {
        "uri": post.get("uri"),
        "cid": post.get("cid"),
        "did": did,
        "handle": (post.get("author") or {}).get("handle"),
        "date_creation": rec.get("createdAt"),
        "date_indexation": post.get("indexedAt"),
        "texte": rec.get("text") or "",
        "langues": ",".join(rec.get("langs") or []) or None,
        "reponse_a": (reply.get("parent") or {}).get("uri"),
        "fil_racine": (reply.get("root") or {}).get("uri"),
        "cite": cite.get("uri"),
        "lien_externe": externe,
        "type_media": embed.get("$type"),
        "nb_reponses": post.get("replyCount"),
        "nb_republications": post.get("repostCount"),
        "nb_citations": post.get("quoteCount"),
        "nb_likes": post.get("likeCount"),
        "date_collecte": collected_at,
    }


# --- collection --------------------------------------------------------------------------


class Client:
    def __init__(self, pause: float):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.pause = pause
        self.requetes = 0

    def get(self, method: str, **params) -> dict:
        for essai in range(4):
            time.sleep(self.pause)
            self.requetes += 1
            resp = self.session.get(f"{APPVIEW}/{method}", params=params, timeout=TIMEOUT)
            if resp.status_code == 429 or resp.status_code >= 500:
                time.sleep(int(resp.headers.get("Retry-After", 0) or 0) or 5 * (essai + 1))
                continue
            if resp.status_code == 400:
                erreur = (resp.json() if resp.content else {}).get("error", "")
                if erreur in COMPTE_INDISPONIBLE or "not found" in resp.text.lower():
                    raise CompteIndisponible(erreur or resp.text[:80])
            resp.raise_for_status()
            return resp.json()
        resp.raise_for_status()
        raise RuntimeError(f"{method} : échec après 4 essais ({resp.status_code})")

    def posts(self, did: str, collected_at: datetime) -> list[dict]:
        lignes: dict[str, dict] = {}
        cursor = None
        while True:
            params = {"actor": did, "limit": 100, "filter": "posts_with_replies"}
            if cursor:
                params["cursor"] = cursor
            page = self.get("app.bsky.feed.getAuthorFeed", **params)
            for item in page.get("feed", []):
                ligne = ligne_post(item, did, collected_at)
                if ligne and ligne["uri"] not in lignes:
                    lignes[ligne["uri"]] = ligne
            cursor = page.get("cursor")
            if not cursor or not page.get("feed"):
                return list(lignes.values())


def lire_seed() -> list[dict]:
    with open(SEED, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rebuild_tables(db: Path) -> None:
    con = duckdb.connect(str(db))
    posts = (RAW_DIR / "posts" / "*.parquet").as_posix()
    collectes = (RAW_DIR / "collectes" / "*.parquet").as_posix()
    if list((RAW_DIR / "posts").glob("*.parquet")):
        con.execute(
            "CREATE OR REPLACE TABLE raw_bluesky_posts AS "
            f"SELECT * FROM read_parquet('{posts}', union_by_name = true)"
        )
    else:
        con.execute("DROP TABLE IF EXISTS raw_bluesky_posts")
    con.execute(
        "CREATE OR REPLACE TABLE raw_bluesky_collectes AS "
        f"SELECT * FROM read_parquet('{collectes}', union_by_name = true)"
    )
    a_posts = bool(list((RAW_DIR / "posts").glob("*.parquet")))
    n = con.execute("SELECT count(*) FROM raw_bluesky_posts").fetchone()[0] if a_posts else 0
    con.close()
    print(f"[ok] base : {n} posts")


def ecrire(df: pd.DataFrame, chemin: Path) -> None:
    con = duckdb.connect()
    con.register("df", df)
    con.execute(f"COPY df TO '{chemin.as_posix()}'")
    con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--comptes", help="DIDs séparés par des virgules (défaut : tout le seed)")
    ap.add_argument("--pause", type=float, default=0.2, help="secondes entre deux requêtes")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()

    seed = lire_seed()
    suivis = {r["did"] for r in seed if r["statut_collecte"] == "ok"}
    (RAW_DIR / "posts").mkdir(parents=True, exist_ok=True)
    (RAW_DIR / "collectes").mkdir(parents=True, exist_ok=True)

    # accounts no longer followed: their posts leave our files
    for f in (RAW_DIR / "posts").glob("*.parquet"):
        if f.stem not in {nom_fichier(d) for d in suivis}:
            f.unlink()
            print(f"[retiré] {f.stem} (plus suivi)")

    cibles = [d for d in (args.comptes.split(",") if args.comptes else sorted(suivis))]
    client = Client(args.pause)
    collected_at = datetime.now(UTC).replace(microsecond=0)
    statuts = []
    for i, did in enumerate(cibles, 1):
        fichier = RAW_DIR / "posts" / f"{nom_fichier(did)}.parquet"
        statut = {"did": did, "date_collecte": collected_at, "nb_posts": None, "erreur": None}
        try:
            profil = client.get("app.bsky.actor.getProfile", actor=did)
            statut.update(
                handle=profil.get("handle"),
                nom=profil.get("displayName"),
                abonnes=profil.get("followersCount"),
                nb_posts_profil=profil.get("postsCount"),
                compte_cree_le=profil.get("createdAt"),
                verification=(profil.get("verification") or {}).get("verifiedStatus"),
            )
            lignes = client.posts(did, collected_at)
            statut["nb_posts"] = len(lignes)
            if lignes:
                ecrire(pd.DataFrame(lignes), fichier)
            elif fichier.exists():
                fichier.unlink()
        except CompteIndisponible as e:
            statut["erreur"] = f"compte indisponible : {e}"
            if fichier.exists():
                fichier.unlink()
        except (requests.RequestException, RuntimeError) as e:
            statut["erreur"] = str(e)[:300]  # previous snapshot kept
        statuts.append(statut)
        n = statut["nb_posts"] if statut["nb_posts"] is not None else "-"
        print(
            f"[{i}/{len(cibles)}] {did} : {n}"
            + (f"  ({statut['erreur'][:80]})" if statut["erreur"] else "")
        )

    stamp = collected_at.strftime("%Y-%m-%d_%H%M%S")
    ecrire(pd.DataFrame(statuts), RAW_DIR / "collectes" / f"{stamp}.parquet")
    n_err = sum(1 for s in statuts if s["erreur"])
    n_posts = sum(s["nb_posts"] or 0 for s in statuts)
    n_ok = len(cibles) - n_err
    print(f"[ok] {n_posts} posts de {n_ok}/{len(cibles)} comptes ({client.requetes} requêtes)")
    rebuild_tables(args.db)
    return 1 if cibles and n_err == len(cibles) else 0


if __name__ == "__main__":
    sys.exit(main())
