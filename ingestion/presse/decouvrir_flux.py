"""Find and check the RSS feeds of candidate media sites (legal signals included).

For each site of ingestion/presse/sites_candidats.csv:
  1. legal signals: /.well-known/tdmrep.json, <meta name="tdm-reservation">,
     HTTP header tdm-reservation, robots.txt (with * and $ wildcards, which
     urllib.robotparser does not support) and mentions of text and data mining
     in robots.txt;
  2. feed discovery: <link rel="alternate" type="application/rss+xml|atom+xml">
     on the home page and on the RSS index pages given in the candidate list,
     links ending in .xml / containing "rss" or "feed" on those index pages,
     plus the feed URLs given explicitly;
  3. each feed: HTTP status with our honest client name, parseable or not,
     number of items, allowed by robots.txt.

Writes data/out/flux_candidats.csv (one row per feed) and
data/out/sites_candidats_signaux.csv (one row per site). Nothing is collected:
the curated result goes into dbt/seeds/flux_rss.csv by hand.

Usage:
  python ingestion/presse/decouvrir_flux.py [--media lemonde,tf1info]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import feedparser
import requests

ROOT = Path(__file__).resolve().parents[2]
CANDIDATS = Path(__file__).with_name("sites_candidats.csv")
OUT_DIR = ROOT / "data" / "out"
USER_AGENT = "paroles-actes/0.1 (+https://github.com/AMin-dSet/paroles-actes)"
UA_TOKEN = "paroles-actes"
TIMEOUT = 25
PAUSE_S = 0.5
MAX_FEEDS_PER_SITE = 40

session = requests.Session()
session.headers["User-Agent"] = USER_AGENT


def get(url: str) -> requests.Response | None:
    try:
        return session.get(url, timeout=TIMEOUT, allow_redirects=True)
    except requests.RequestException:
        return None


# --- robots.txt -------------------------------------------------------------


def parse_robots(text: str) -> dict[str, list[tuple[str, str]]]:
    """user-agent (lowercase) -> [(allow|disallow, pattern)]."""
    groups: dict[str, list[tuple[str, str]]] = {}
    agents: list[str] = []
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (x.strip() for x in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if not last_was_agent:
                agents = []
            agents.append(value.lower())
            groups.setdefault(value.lower(), [])
            last_was_agent = True
        elif key in ("allow", "disallow"):
            last_was_agent = False
            for a in agents:
                groups[a].append((key, value))
        else:
            last_was_agent = False
    return groups


def pattern_to_regex(pattern: str) -> re.Pattern:
    anchored = pattern.endswith("$")
    body = re.escape(pattern.rstrip("$")).replace(r"\*", ".*")
    return re.compile("^" + body + ("$" if anchored else ""))


def robots_allows(groups: dict, url: str) -> bool:
    """RFC 9309: the longest matching rule wins; on a tie, allow wins."""
    rules = groups.get(UA_TOKEN) or groups.get("*") or []
    parsed = urlparse(url)
    path = (parsed.path or "/") + (f"?{parsed.query}" if parsed.query else "")
    matches = [
        (len(pattern), kind == "allow")
        for kind, pattern in rules
        if pattern and pattern_to_regex(pattern).match(path)
    ]
    return max(matches)[1] if matches else True


# --- HTML -------------------------------------------------------------------


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.alternates: list[str] = []
        self.anchors: list[str] = []
        self.tdm_meta: str | None = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "link" and "alternate" in a.get("rel", "").lower():
            if any(t in a.get("type", "").lower() for t in ("rss", "atom")) and a.get("href"):
                self.alternates.append(a["href"])
        elif tag == "a" and a.get("href"):
            self.anchors.append(a["href"])
        elif tag == "meta" and a.get("name", "").lower() == "tdm-reservation":
            self.tdm_meta = a.get("content")


def parse_html(text: str) -> LinkParser:
    p = LinkParser()
    try:
        p.feed(text)
    except Exception:  # malformed HTML: keep what was parsed
        pass
    return p


FEEDISH = re.compile(r"(rss|feed|atom|\.xml)", re.IGNORECASE)
NOT_FEED = re.compile(r"(sitemap|\.(jpg|png|pdf|css|js)$|mailto:|javascript:)", re.IGNORECASE)


# --- checks -----------------------------------------------------------------


def site_signals(url_site: str) -> dict:
    base = f"{urlparse(url_site).scheme}://{urlparse(url_site).netloc}"
    sig = {"tdmrep": None, "tdm_meta": None, "tdm_header": None, "robots_tdm": None}
    r = get(base + "/.well-known/tdmrep.json")
    if r is not None and r.ok:
        try:
            data = r.json()
            entries = data if isinstance(data, list) else [data]
            sig["tdmrep"] = ";".join(
                f"{e.get('location', '')}={e.get('tdm-reservation')}" for e in entries
            )[:300]
        except (json.JSONDecodeError, AttributeError):
            sig["tdmrep"] = "illisible"
    r = get(base + "/robots.txt")
    robots_text = r.text if r is not None and r.ok else ""
    m = re.search(r"[^\n]*(tdm|text and data mining|fouille)[^\n]*", robots_text, re.IGNORECASE)
    sig["robots_tdm"] = m.group(0).strip()[:200] if m else None
    home = get(url_site)
    sig["home_status"] = home.status_code if home is not None else None
    sig["tdm_header"] = home.headers.get("tdm-reservation") if home is not None else None
    parser = parse_html(home.text) if home is not None and home.ok else LinkParser()
    sig["tdm_meta"] = parser.tdm_meta
    sig["_robots"] = parse_robots(robots_text)
    sig["_home_feeds"] = [urljoin(home.url, h) for h in parser.alternates] if home else []
    return sig


def reserve_tdm(sig: dict) -> str:
    if (sig["tdmrep"] and "=1" in sig["tdmrep"]) or sig["tdm_meta"] == "1":
        return "oui"
    if sig["tdm_header"] == "1" or sig["robots_tdm"]:
        return "oui"
    if sig["tdmrep"] and "=0" in sig["tdmrep"]:
        return "non"
    if sig["home_status"] in (401, 403, 429) or sig["home_status"] is None:
        return "inconnu"
    return "non"


def index_feeds(page_url: str) -> list[str]:
    r = get(page_url)
    if r is None or not r.ok:
        return []
    ctype = r.headers.get("content-type", "")
    if "xml" in ctype or r.text.lstrip().startswith("<?xml"):
        return [page_url]  # the "index page" is itself a feed
    p = parse_html(r.text)
    found = [urljoin(r.url, h) for h in p.alternates]
    host = urlparse(r.url).netloc.removeprefix("www.")
    for h in p.anchors:
        u = urljoin(r.url, h)
        if (
            FEEDISH.search(urlparse(u).path + urlparse(u).query)
            and not NOT_FEED.search(u)
            and urlparse(u).netloc.removeprefix("www.").endswith(host.split(".", 1)[-1])
        ):
            found.append(u)
    return found


def check_feed(url: str, robots: dict) -> dict:
    row = {"flux_rss": url, "http_status": None, "n_items": 0, "titre_flux": None}
    row["robots_ok"] = robots_allows(robots, url)
    r = get(url)
    if r is None:
        row["erreur"] = "pas de réponse"
        return row
    row["http_status"] = r.status_code
    row["url_finale"] = r.url if r.url != url else None
    if not r.ok:
        row["erreur"] = f"HTTP {r.status_code}"
        return row
    parsed = feedparser.parse(r.content)
    row["n_items"] = len(parsed.entries)
    row["titre_flux"] = (parsed.feed.get("title") or "")[:120] or None
    if not parsed.entries:
        row["erreur"] = "pas un flux (ou vide)"
    else:
        dates = [e.get("published_parsed") or e.get("updated_parsed") for e in parsed.entries]
        dates = [d for d in dates if d]
        row["dernier_article"] = time.strftime("%Y-%m-%d", max(dates)) if dates else None
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--media")
    args = ap.parse_args()
    only = set(args.media.split(",")) if args.media else None

    with open(CANDIDATS, encoding="utf-8") as f:
        sites = [s for s in csv.DictReader(f) if not only or s["media_id"] in only]

    feeds_out, sites_out = [], []
    for site in sites:
        sig = site_signals(site["url_site"])
        reserve = reserve_tdm(sig)
        urls = list(sig["_home_feeds"])
        for extra in filter(None, (site.get("pages_rss") or "").split("|")):
            urls += index_feeds(extra.strip())
            time.sleep(PAUSE_S)
        seen, unique = set(), []
        for u in urls:
            key = u.split("#")[0]
            if key not in seen:
                seen.add(key)
                unique.append(key)
        n_ok = 0
        for u in unique[:MAX_FEEDS_PER_SITE]:
            row = check_feed(u, sig["_robots"])
            n_ok += bool(row["n_items"] and row["robots_ok"])
            feeds_out.append({"media_id": site["media_id"], **row})
            time.sleep(PAUSE_S)
        sites_out.append(
            {
                "media_id": site["media_id"],
                "url_site": site["url_site"],
                "home_status": sig["home_status"],
                "reserve_tdm": reserve,
                "tdmrep": sig["tdmrep"],
                "tdm_meta": sig["tdm_meta"],
                "tdm_header": sig["tdm_header"],
                "robots_tdm": sig["robots_tdm"],
                "n_flux_trouves": len(unique),
                "n_flux_utilisables": n_ok,
            }
        )
        print(
            f"{site['media_id']:<22} accueil={sig['home_status']} réserve_tdm={reserve:<8}"
            f" flux trouvés={len(unique):>3} utilisables={n_ok:>3}",
            flush=True,
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, rows in (("flux_candidats", feeds_out), ("sites_candidats_signaux", sites_out)):
        if not rows:
            continue
        fields = list(dict.fromkeys(k for r in rows for k in r))
        with open(OUT_DIR / f"{name}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
    print(f"[ok] {len(feeds_out)} flux testés -> {OUT_DIR / 'flux_candidats.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
