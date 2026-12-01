"""Exploration (discovery, not a validated indicator): recurring words and
expressions in collected press titles and summaries.

For each n-gram (1 to 3 words, stop words removed at the edges) counts the
number of articles and the number of distinct media using it. Expressions
used by many different media are candidates for shared "éléments de langage"
or simply for the news agenda of the day: telling them apart needs a longer
period and a validated method (project.md, sections 5.4 and 6).

Usage:
  python analysis/termes_presse.py [--min-medias 5] [--top 40] [--depuis 2026-12-01]
"""

from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.duckdb"

# Small French stop-word list (articles, pronouns, auxiliaries, frequent
# function words and press boilerplate). Kept explicit and versioned.
STOP = set(
    """
    a à au aux avec ce ces cet cette d da dans de des du elle elles en et eux il ils je
    j l la le les leur leurs lui m ma mais me même mes moi mon n ne ni nos notre nous on
    ou où par pas pour qu que qui s sa sans se ses si son sont sur t ta te tes toi ton tu
    un une vos votre vous y c est été être avoir a ont fait faire plus moins très tout
    tous toute toutes après avant entre contre vers chez sous selon comme dont alors aussi
    bien encore déjà ainsi donc car lors quand celui celle ceux cela ça ici là non oui
    va vont peut doit faut sera seront était étaient avait avaient
    lire aussi article vidéo direct info infos actu actualité suivez notre nos selon
    lundi mardi mercredi jeudi vendredi samedi dimanche janvier février mars avril mai juin
    juillet août septembre octobre novembre décembre 1er
    """.split()
)
WORD_RE = re.compile(r"[a-zà-öø-ÿœæ0-9]+(?:[-'][a-zà-öø-ÿœæ0-9]+)*", re.IGNORECASE)


def tokens(text: str) -> list[str]:
    text = text.lower().replace("’", "'")
    words = []
    for w in WORD_RE.findall(text):
        # split elided articles: l'assemblée -> assemblée
        if "'" in w and w.split("'", 1)[0] in {"l", "d", "j", "qu", "n", "s", "c", "m", "t"}:
            w = w.split("'", 1)[1]
        words.append(w)
    return words


def ngrams(words: list[str], n: int):
    for i in range(len(words) - n + 1):
        g = words[i : i + n]
        if g[0] in STOP or g[-1] in STOP or g[0].isdigit():
            continue
        if n == 1 and len(g[0]) < 4:
            continue
        yield " ".join(g)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DB_PATH)
    ap.add_argument("--min-medias", type=int, default=5)
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--depuis", help="date minimale de publication (AAAA-MM-JJ)")
    args = ap.parse_args()

    con = duckdb.connect(str(args.db), read_only=True)
    where = f"where date_publication >= '{args.depuis}'" if args.depuis else ""
    rows = con.execute(
        f"select media_id, coalesce(titre, '') || ' . ' || coalesce(resume, '') "
        f"from stg_presse__articles {where}"
    ).fetchall()
    n_medias_total = con.execute(
        f"select count(distinct media_id) from stg_presse__articles {where}"
    ).fetchone()[0]
    con.close()

    articles = defaultdict(int)
    medias = defaultdict(set)
    for media_id, text in rows:
        seen = set()
        for sentence in re.split(r"[.!?:;«»\"()]", text):
            words = tokens(sentence)
            for n in (1, 2, 3):
                seen.update(ngrams(words, n))
        for g in seen:
            articles[g] += 1
            medias[g].add(media_id)

    print(f"{len(rows)} articles, {n_medias_total} médias\n")
    for n in (3, 2, 1):
        cands = [
            (g, len(medias[g]), articles[g])
            for g in articles
            if len(g.split()) == n and len(medias[g]) >= args.min_medias
        ]
        cands.sort(key=lambda x: (-x[1], -x[2], x[0]))
        print(f"== {n}-grammes employés par au moins {args.min_medias} médias")
        for g, nm, na in cands[: args.top]:
            print(f"  {g:<40} {nm:>3} médias  {na:>4} articles")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
