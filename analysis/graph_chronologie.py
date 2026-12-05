"""Figure: attention to each theme over time, by source, with the chronology of events.

Small multiples, one row per theme: monthly share of documents mentioning the theme
in three sources (Assemblée speeches, executive speeches and interviews from
vie-publique.fr, YouTube titles), each curve scaled to its own maximum (index 0-1)
so that the timing of peaks can be compared, not the levels. A source is only drawn
over the months it covers (never zeros where it has no data). Events of the
evenements seed are numbered markers on the rows of their themes; the numbered list
below gives date, label and reference.

EXPERIMENTAL: see docs/methodologie/themes_periodes.md.

Usage:
  python analysis/graph_chronologie.py [--out data/out/chronologie_themes.html]
"""

from __future__ import annotations

import argparse
import html
import json
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.duckdb"
OUT_PATH = ROOT / "data" / "out" / "chronologie_themes.html"

# Three series at most in small multiples (dataviz palette: first three slots
# validated all-pairs in both modes).
SOURCES = [
    ("an_seance", "Assemblée (séance)", "--s1"),
    ("dila", "Exécutif (vie-publique)", "--s2"),
    ("youtube", "YouTube", "--s3"),
]
THEMES = [
    "retraites", "dette_finances", "budget", "energie", "iran", "ukraine_russie",
    "institutions", "education", "securite", "agriculture", "eau_megabassines",
    "numerique_ia", "medias", "immigration",
]  # fmt: skip
DEBUT = date(2022, 7, 1)
# event markers: minimum horizontal gap (px) before a marker shares a lane, lanes per row
EV_MIN_GAP, EV_LANES, EV_LANE_H = 14, 4, 14


def load(db: Path):
    con = duckdb.connect(str(db), read_only=True)
    rows = con.execute(
        """
        select theme_id, theme, source, mois::date, part, n_documents_theme, n_documents
        from mart_themes_mois
        where donnees_suffisantes and source in ('an_seance', 'dila', 'youtube')
          and mois >= ? and mois < date_trunc('month', current_date)
        order by mois
        """,
        [DEBUT],
    ).fetchall()
    evenements = con.execute(
        """select evenement_id, libelle, date_debut, date_fin, themes, reference_type,
                  reference, reference_libelle, statut
           from evenements order by date_debut"""
    ).fetchall()
    con.close()
    return rows, evenements


def reference_url(rtype: str, ref: str | None) -> str | None:
    if not ref:
        return None
    if rtype == "dila":
        return ref
    if rtype == "youtube":
        return f"https://www.youtube.com/watch?v={ref}"
    if rtype == "an_scrutin":
        num = ref.split("V")[-1]
        leg = ref[ref.index("L") + 1 : ref.index("V")]
        return f"https://www.assemblee-nationale.fr/dyn/{leg}/scrutins/{num}"
    return None


def build_html(rows, evenements) -> str:
    mois = sorted({r[3] for r in rows})
    m0, m1 = mois[0], mois[-1]
    n_mois = (m1.year - m0.year) * 12 + m1.month - m0.month

    def xpos(d: date) -> float:
        return ((d.year - m0.year) * 12 + d.month - m0.month + (d.day - 1) / 31) / n_mois

    series: dict[tuple[str, str], list] = {}
    libelles = {}
    for theme_id, theme, source, m, part, n_t, n in rows:
        series.setdefault((theme_id, source), []).append((m, part, n_t, n))
        libelles[theme_id] = theme
    themes = [t for t in THEMES if t in libelles]
    ev_num = {e[0]: i + 1 for i, e in enumerate(evenements)}
    m1_end = date(m1.year + m1.month // 12, m1.month % 12 + 1, 1)

    width, left, right, row_h, gap, top = 1100, 190, 20, 58, 14, 34
    plot_w = width - left - right
    height = top + len(themes) * (row_h + gap) + 30
    out = [
        f'<svg viewBox="0 0 {width} {height}" role="img" '
        'aria-label="Attention aux thèmes par mois et par source, avec les événements">'
    ]
    # year ticks
    for year in range(m0.year, m1.year + 1):
        d = date(year, 1, 1)
        if d < m0:
            continue
        x = left + xpos(d) * plot_w
        out.append(
            f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="{top - 6}" y2="{height - 26}"/>'
            f'<text class="tick" x="{x + 3:.1f}" y="{top - 10}">{year}</text>'
        )
    for i, theme_id in enumerate(themes):
        y0 = top + i * (row_h + gap)
        out.append(
            f'<text class="rowlab" x="{left - 10}" y="{y0 + row_h / 2 + 4}" text-anchor="end">'
            f"{html.escape(libelles[theme_id])}</text>"
            f'<line class="base" x1="{left}" x2="{left + plot_w}" y1="{y0 + row_h}" y2="{y0 + row_h}"/>'
        )
        # events of this theme, within the plotted months; close markers go on the
        # next free lane so their numbers stay readable
        lanes_x = [float("-inf")] * EV_LANES
        for e in evenements:
            if theme_id not in (e[4] or "").split("|") or not m0 <= e[2] < m1_end:
                continue
            x = left + xpos(e[2]) * plot_w
            free = [k for k in range(EV_LANES) if x - lanes_x[k] >= EV_MIN_GAP]
            lane = free[0] if free else min(range(EV_LANES), key=lanes_x.__getitem__)
            lanes_x[lane] = x
            cy = y0 + 6 + lane * EV_LANE_H
            tip = json.dumps({"n": ev_num[e[0]], "l": e[1], "d": e[2].isoformat(), "r": e[7]})
            out.append(
                f"<g class=\"ev\" data-tip='{html.escape(tip)}'>"
                f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y0}" y2="{y0 + row_h}"/>'
                f'<circle cx="{x:.1f}" cy="{cy}" r="6.5"/>'
                f'<text x="{x:.1f}" y="{cy + 3.5}" text-anchor="middle">{ev_num[e[0]]}</text></g>'
            )
        for source, nom, var in SOURCES:
            pts = series.get((theme_id, source), [])
            if not pts:
                continue
            vmax = max(p[1] for p in pts) or 1
            coords = []
            for m, part, n_t, n in pts:
                x = left + xpos(m) * plot_w
                y = y0 + row_h - (part / vmax) * (row_h - 14)
                coords.append((x, y, m, part, n_t, n))
            # break the line where a month is missing (no data for this source)
            path, prev = [], None
            for x, y, m, *_ in coords:
                gap_month = (
                    prev is not None and (m.year - prev.year) * 12 + m.month - prev.month > 1
                )
                path.append(f"{'M' if prev is None or gap_month else 'L'}{x:.1f},{y:.1f}")
                prev = m
            out.append(f'<path class="line" style="stroke:var({var})" d="{" ".join(path)}"/>')
            for x, y, m, part, n_t, n in coords:
                tip = json.dumps(
                    {
                        "t": libelles[theme_id],
                        "s": nom,
                        "m": m.strftime("%m/%Y"),
                        "p": part,
                        "nt": n_t,
                        "n": n,
                    }  # fmt: skip
                )
                out.append(
                    f'<circle class="hit" cx="{x:.1f}" cy="{y:.1f}" r="6" '
                    f"data-tip='{html.escape(tip)}'/>"
                )
    out.append("</svg>")
    svg = "".join(out)

    legende = "".join(
        f'<span class="key"><svg width="22" height="10" aria-hidden="true"><line x1="0" x2="22" '
        f'y1="5" y2="5" style="stroke:var({var});stroke-width:2"/></svg>{html.escape(nom)}</span>'
        for _s, nom, var in SOURCES
    )
    liste = "".join(
        f"<li><strong>{ev_num[e[0]]}.</strong> {e[2]:%d/%m/%Y}"
        + (f" → {e[3]:%d/%m/%Y}" if e[3] and e[3] != e[2] else "")
        + f" — {html.escape(e[1])} <span class='ref'>("
        + (
            f'<a href="{html.escape(u)}">{html.escape(e[7])}</a>'
            if (u := reference_url(e[5], e[6]))
            else html.escape(e[7] or "")
        )
        + f", {html.escape(e[8])})</span>"
        + ("" if m0 <= e[2] < m1_end else " <em class='ref'>(hors de la période du graphique)</em>")
        + "</li>"
        for e in evenements
    )
    table_rows = "".join(
        f"<tr><td>{html.escape(libelles[t])}</td><td>{html.escape(nom)}</td>"
        f"<td>{m:%m/%Y}</td><td>{part:.2%}</td><td>{n_t}</td><td>{n}</td></tr>"
        for t in themes
        for s, nom, _v in SOURCES
        for m, part, n_t, n in series.get((t, s), [])
    )
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chronologie : l'attention aux grands thèmes (expérimental)</title>
<style>
:root {{ --surface:#ffffff; --page:#f9f9f9; --ink:#191919; --ink2:#666666; --rule:#e5e5e5;
  --s1:#257de0; --s2:#f47230; --s3:#00b894; --ev:#191919; }}
@media (prefers-color-scheme: dark) {{
  :root {{ --surface:#191919; --page:#0b0b0b; --ink:#efefef; --ink2:#9c9c9c; --rule:#333;
    --s1:#338ced; --s2:#e76624; --s3:#00a888; --ev:#efefef; }}
}}
body {{ margin:0; background:var(--page); color:var(--ink);
  font:14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }}
main {{ max-width:1200px; margin:0 auto; padding:24px; }}
.card {{ background:var(--surface); border-radius:8px; padding:20px 24px; }}
h1 {{ font-size:20px; margin:0 0 4px; }}
.badge {{ display:inline-block; font-size:12px; padding:1px 8px; border-radius:10px;
  border:1px solid var(--ink2); color:var(--ink2); margin-left:8px; vertical-align:2px; }}
.lede, .note, .ref {{ color:var(--ink2); }}
.chart svg {{ width:100%; height:auto; display:block; }}
.tick {{ font-size:12px; fill:var(--ink2); }} .rowlab {{ font-size:13px; fill:var(--ink); }}
.grid {{ stroke:var(--rule); stroke-width:1; }} .base {{ stroke:var(--rule); stroke-width:1; }}
.line {{ fill:none; stroke-width:2; stroke-linejoin:round; stroke-linecap:round; }}
.hit {{ fill:transparent; }} .hit:hover {{ fill:var(--ink); }}
.ev line {{ stroke:var(--ev); stroke-width:1; stroke-dasharray:3 3; opacity:.55; }}
.ev circle {{ fill:var(--surface); stroke:var(--ev); stroke-width:1.5; }}
.ev text {{ font-size:10px; fill:var(--ink); font-weight:600; }}
.ev:hover circle {{ fill:var(--rule); }}
.legend {{ display:flex; gap:18px; margin:12px 0 4px; color:var(--ink2); font-size:13px; flex-wrap:wrap; }}
.key {{ display:inline-flex; align-items:center; gap:6px; }}
#tip {{ position:fixed; pointer-events:none; background:var(--surface); color:var(--ink);
  border:1px solid var(--rule); border-radius:6px; padding:8px 10px; font-size:13px;
  box-shadow:0 2px 8px rgba(0,0,0,.15); display:none; max-width:340px; }}
ol {{ padding-left:0; list-style:none; columns:2; column-gap:32px; font-size:13px; }}
li {{ margin-bottom:6px; break-inside:avoid; }}
a {{ color:inherit; }}
table {{ border-collapse:collapse; font-size:12px; margin-top:8px; }}
th, td {{ padding:3px 10px; border-bottom:1px solid var(--rule); text-align:left; }}
td:nth-child(n+4) {{ font-variant-numeric:tabular-nums; }}
details {{ margin-top:16px; }}
</style></head><body><main><div class="card">
<h1>Les grands thèmes dans le temps<span class="badge">expérimental</span></h1>
<p class="lede">Part mensuelle des documents qui mentionnent chaque thème, dans trois sources :
interventions en séance à l'Assemblée, discours et interviews de l'exécutif (vie-publique.fr),
titres des vidéos YouTube suivies. Chaque courbe est rapportée à son propre maximum : on compare
<strong>le calendrier des pics</strong>, pas les niveaux. De {m0:%m/%Y} à {m1:%m/%Y}.</p>
<div class="legend">{legende}<span class="key"><svg width="16" height="16" aria-hidden="true">
<circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor"/></svg>événement (liste ci-dessous)</span></div>
<div class="chart">{svg}</div>
<p class="note"><strong>Lecture.</strong> Une ligne par thème ; une courbe s'interrompt quand la
source ne couvre pas la période (YouTube depuis juin 2024 ; Assemblée : 16e puis 17e législature,
avec les interruptions de session). Les thèmes sont repérés par des listes de mots (fichier
<code>themes.csv</code>), identiques pour toutes les sources : un document qui cite un thème
n'en traite pas forcément. Les dates d'événements viennent de documents de nos sources et sont
<strong>à valider</strong>.</p>
<h2 style="font-size:15px;margin:16px 0 8px">Événements</h2>
<ol>{liste}</ol>
<p class="note">Sources : Assemblée nationale (open data, Licence Ouverte), DILA (métadonnées
des discours publics de vie-publique.fr, Licence Ouverte v2.0), API YouTube Data v3.
Méthode : docs/methodologie/themes_periodes.md. Généré le {date.today():%d/%m/%Y}.</p>
<details><summary>Voir les données en tableau</summary>
<table><thead><tr><th>Thème</th><th>Source</th><th>Mois</th><th>Part</th><th>Documents du thème</th>
<th>Documents du mois</th></tr></thead><tbody>{table_rows}</tbody></table></details>
</div></main>
<div id="tip" role="tooltip"></div>
<script>
const tip = document.getElementById('tip');
const esc = t => String(t).replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[c]);
document.querySelectorAll('[data-tip]').forEach(el => {{
  el.addEventListener('mousemove', e => {{
    const d = JSON.parse(el.dataset.tip);
    tip.innerHTML = d.s
      ? `<strong>${{esc(d.t)}}</strong> · ${{esc(d.s)}}<br>${{esc(d.m)}} : <strong>${{(d.p * 100).toFixed(1)}} %</strong> des documents (${{d.nt}} sur ${{d.n}})`
      : `<strong>${{d.n}}. ${{esc(d.l)}}</strong><br>${{esc(d.d)}}<br><span style="opacity:.75">${{esc(d.r || '')}}</span>`;
    tip.style.display = 'block';
    const x = Math.min(e.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
    tip.style.left = x + 'px'; tip.style.top = (e.clientY + 14) + 'px';
  }});
  el.addEventListener('mouseleave', () => tip.style.display = 'none');
}});
</script></body></html>
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DB_PATH)
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    args = ap.parse_args()
    rows, evenements = load(args.db)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build_html(rows, evenements), encoding="utf-8")
    print(f"[ok] figure écrite : {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
