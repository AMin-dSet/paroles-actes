"""Figure: political figures given or relayed the floor on media and creator channels.

Reads mart_youtube_invites_famille and writes a self-contained HTML/SVG heatmap
(channel × political family, share of the channel's detected guest appearances),
with the sequential ramp of graph_accord_groupes, a hover tooltip (share, count,
names), a table view and a dark mode. Channels under the data-sufficiency threshold
are shown below, hatched. Families are in the order of the familles_politiques seed
(seats in the Assemblée for families with a group, then other parties
alphabetically), not on a left-right axis chosen by us.

EXPERIMENTAL indicator: see docs/methodologie/invites_youtube.md. Only shares within
a channel are meaningful; detection depends on each channel's title conventions.

Usage:
  python analysis/graph_invites.py [--out data/out/invites_youtube.html] [--min 5]
"""

from __future__ import annotations

import argparse
import html
import json
import re
from datetime import date
from pathlib import Path

import duckdb
from graph_accord_groupes import RAMP, ramp_color

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.duckdb"
OUT_PATH = ROOT / "data" / "out" / "invites_youtube.html"


def nom_court(nom: str) -> str:
    """Channel name for the axis: cut at " • " or "|" (taglines), at most 34 characters."""
    return re.split(r" • |\|", nom)[0].strip()[:34]


def load(db: Path, min_apparitions: int):
    con = duckdb.connect(str(db), read_only=True)
    rows = con.execute(
        """
        select chaine_id, trim(chaine), famille, ordre_famille, apparitions, personnes,
               apparitions_chaine, part, donnees_suffisantes, personnes_ids
        from mart_youtube_invites_famille
        where apparitions_chaine >= ?
        """,
        [min_apparitions],
    ).fetchall()
    names = dict(con.execute("select personne_id, nom_complet from int_personnes").fetchall())
    period = con.execute(
        "select min(date_publication)::date, max(date_publication)::date from stg_youtube__videos"
    ).fetchone()
    n_channels = con.execute(
        """select count(*) from chaines_youtube
           where type_acteur in ('media', 'createur') and statut_collecte = 'ok'"""
    ).fetchone()[0]
    con.close()
    return rows, names, period, n_channels


def build_html(rows, names, period, n_channels, min_apparitions: int) -> str:
    families = [f for f, _ in sorted({(r[2], r[3]) for r in rows}, key=lambda x: (x[1], x[0]))]
    channels = sorted(
        {(r[0], r[1], r[6], r[8]) for r in rows}, key=lambda c: (not c[3], -c[2], c[1])
    )
    data = {(r[0], r[2]): r for r in rows}

    cell, gap, left, top, right = 30, 2, 250, 170, 70
    n_ok = sum(1 for c in channels if c[3])
    sep = 24  # vertical space between sufficient and insufficient channels
    height = top + len(channels) * cell + (sep if n_ok < len(channels) else 0) + 10
    width = left + len(families) * cell + right

    out = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Part des invités '
        'politiques détectés par famille, pour chaque chaîne">'
    ]
    for j, fam in enumerate(families):
        x = left + j * cell + cell / 2
        out.append(
            f'<text class="tick" transform="translate({x + 4},{top - 8}) rotate(-60)">'
            f"{html.escape(fam)}</text>"
        )
    out.append(
        f'<text class="tick head" x="{left + len(families) * cell + 8}" y="{top - 8}">'
        "apparitions</text>"
    )
    for i, (cid, name, n_total, ok) in enumerate(channels):
        y = top + i * cell + (sep if not ok else 0)
        if not ok and i == n_ok:
            out.append(
                f'<text class="tick sep" x="{left}" y="{y - 8}">données insuffisantes '
                f"(moins de 20 apparitions détectées)</text>"
            )
        out.append(
            f'<text class="tick" x="{left - 8}" y="{y + cell / 2 + 4}" text-anchor="end">'
            f"{html.escape(nom_court(name))}</text>"
        )
        out.append(
            f'<text class="tick num" x="{left + len(families) * cell + 8}" '
            f'y="{y + cell / 2 + 4}">{n_total}</text>'
        )
        for j, fam in enumerate(families):
            x = left + j * cell
            r = data.get((cid, fam))
            if r is None:
                out.append(
                    f'<rect class="empty" x="{x + gap / 2}" y="{y + gap / 2}" '
                    f'width="{cell - gap}" height="{cell - gap}" rx="4"/>'
                )
                continue
            part, n, ids = r[7], r[4], r[9]
            tip = json.dumps(
                {
                    "c": name,
                    "f": fam,
                    "p": part,
                    "n": n,
                    "t": n_total,
                    "ok": ok,
                    "who": sorted(names.get(p, p) for p in ids.split("|")),
                }
            )
            fill = f"var(--c{round(part * 100)})" if ok else "url(#hatch)"
            out.append(
                f'<rect class="cell" x="{x + gap / 2}" y="{y + gap / 2}" width="{cell - gap}" '
                f'height="{cell - gap}" rx="4" fill="{fill}" data-tip=\'{html.escape(tip)}\'/>'
            )
    out.append("</svg>")
    svg = "".join(out)

    css_vars_light = "".join(f"--c{k}:{ramp_color(k / 100, RAMP)};" for k in range(101))
    css_vars_dark = "".join(f"--c{k}:{ramp_color(k / 100, RAMP[::-1])};" for k in range(101))
    stops_light = "".join(
        f'<stop offset="{k}%" stop-color="{ramp_color(k / 100, RAMP)}"/>' for k in range(0, 101, 10)
    )
    stops_dark = "".join(
        f'<stop offset="{k}%" stop-color="{ramp_color(k / 100, RAMP[::-1])}"/>'
        for k in range(0, 101, 10)
    )
    table_rows = "".join(
        f"<tr><td>{html.escape(r[1])}</td><td>{html.escape(r[2])}</td><td>{r[7]:.0%}</td>"
        f"<td>{r[4]}</td><td>{r[6]}</td><td>{'oui' if r[8] else 'non'}</td>"
        f"<td>{html.escape(', '.join(sorted(names.get(p, p) for p in r[9].split('|'))))}</td></tr>"
        for r in sorted(rows, key=lambda r: (not r[8], -r[6], r[1], r[3]))
    )
    shown = len(channels)

    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Invités politiques des chaînes YouTube (expérimental)</title>
<style>
:root {{ --surface:#ffffff; --page:#f9f9f9; --ink:#191919; --ink2:#666666; --rule:#e5e5e5;
  --hatch:#bdbdbd; {css_vars_light} }}
@media (prefers-color-scheme: dark) {{
  :root {{ --surface:#191919; --page:#0b0b0b; --ink:#efefef; --ink2:#9c9c9c; --rule:#333;
    --hatch:#555; {css_vars_dark} }}
  .legend-light {{ display:none }} .legend-dark {{ display:inline }}
}}
@media (prefers-color-scheme: light) {{ .legend-dark {{ display:none }} }}
body {{ margin:0; background:var(--page); color:var(--ink);
  font:14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }}
main {{ max-width:1200px; margin:0 auto; padding:24px; }}
.card {{ background:var(--surface); border-radius:8px; padding:20px 24px; }}
h1 {{ font-size:20px; margin:0 0 4px; }}
.badge {{ display:inline-block; font-size:12px; padding:1px 8px; border-radius:10px;
  border:1px solid var(--ink2); color:var(--ink2); margin-left:8px; vertical-align:2px; }}
.lede, .note {{ color:var(--ink2); }}
.chart svg {{ width:100%; height:auto; display:block; }}
.tick {{ font-size:12px; fill:var(--ink2); }} .tick.num {{ font-variant-numeric:tabular-nums; }}
.tick.sep {{ font-style:italic; }}
.empty {{ fill:none; stroke:var(--rule); stroke-width:1; }}
.cell {{ stroke:none; }} .cell:hover {{ stroke:var(--ink); stroke-width:2; }}
#tip {{ position:fixed; pointer-events:none; background:var(--surface); color:var(--ink);
  border:1px solid var(--rule); border-radius:6px; padding:8px 10px; font-size:13px;
  box-shadow:0 2px 8px rgba(0,0,0,.15); display:none; max-width:320px; }}
#tip hr {{ border:0; border-top:1px solid var(--rule); margin:6px 0; }}
#tip .who {{ color:var(--ink2); }}
.legend {{ display:flex; align-items:center; gap:10px; margin:12px 0 4px; color:var(--ink2); font-size:12px; flex-wrap:wrap; }}
table {{ border-collapse:collapse; font-size:12px; margin-top:8px; }}
th, td {{ padding:3px 10px; border-bottom:1px solid var(--rule); text-align:left; vertical-align:top; }}
td:nth-child(3), td:nth-child(4), td:nth-child(5) {{ font-variant-numeric:tabular-nums; }}
details {{ margin-top:16px; }}
</style></head><body><main><div class="card">
<h1>Qui parle sur quelles chaînes YouTube ?<span class="badge">expérimental</span></h1>
<p class="lede">Personnalités politiques invitées, ou dont la parole est relayée, dans les vidéos des chaînes
de médias et de créateurs : part de chaque famille politique parmi les apparitions détectées sur la chaîne.
Vidéos publiées du {period[0]:%d/%m/%Y} au {period[1]:%d/%m/%Y} ; {shown} chaînes sur {n_channels}
ont au moins {min_apparitions} apparitions détectées.</p>
<div class="legend">0 %
<svg width="220" height="12" aria-hidden="true">
<defs><linearGradient id="gl">{stops_light}</linearGradient>
<linearGradient id="gd">{stops_dark}</linearGradient></defs>
<rect class="legend-light" width="220" height="12" rx="3" fill="url(#gl)"/>
<rect class="legend-dark" width="220" height="12" rx="3" fill="url(#gd)"/></svg>
100 % des apparitions de la chaîne
<svg width="14" height="14" aria-hidden="true"><rect width="14" height="14" rx="3" fill="url(#hatch)"/></svg>
chaîne avec moins de 20 apparitions (données insuffisantes)
<svg width="14" height="14" aria-hidden="true"><rect x="1" y="1" width="12" height="12" rx="3" fill="none" stroke="var(--rule)"/></svg>
aucune apparition détectée</div>
<svg width="0" height="0" style="position:absolute"><defs>
<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
<rect width="6" height="6" fill="var(--surface)"/><line x1="0" y1="0" x2="0" y2="6" stroke="var(--hatch)" stroke-width="2"/>
</pattern></defs></svg>
<div class="chart">{svg}</div>
<p class="note"><strong>Lecture.</strong> Une ligne se lit seule : elle dit comment se répartissent, par famille,
les personnalités qu'on a pu repérer comme invitées ou citées en train de parler sur cette chaîne.
<strong>On ne compare pas les nombres d'une chaîne à l'autre</strong> : la détection repose sur la façon dont
chaque chaîne écrit ses titres et ses descriptions (« … - Nom », « nous recevons Nom »). Elle ne trouve
qu'environ un quart des apparitions, et beaucoup plus sur les chaînes qui nomment leurs invités dans le titre.
Sur un échantillon de validation relu à la main, 82 % des apparitions détectées étaient justes avant la
dernière correction des règles, et 94 % après (chiffre optimiste : la correction a été faite au vu de cet échantillon).</p>
<p class="note">Ne sont comptées que les personnes de la liste suivie (députés, sénateurs et membres du
gouvernement de la législature, plus une liste de responsables hors Parlement) : un journaliste, un essayiste
ou un militant invité n'apparaît pas. Famille : groupe parlementaire, ou parti pour les non-inscrits et les
personnes hors Parlement ; les membres du gouvernement sans groupe ni parti dans les données de l'Assemblée sont
« non classés ». Les familles suivent l'ordre des places dans l'hémicycle, puis les partis sans groupe par ordre
alphabétique. Survolez une case pour les noms.</p>
<p class="note">Sources : API YouTube Data v3 (métadonnées publiques), Assemblée nationale (Licence Ouverte).
Méthode : docs/methodologie/invites_youtube.md. Généré le {date.today():%d/%m/%Y}.</p>
<details><summary>Voir les données en tableau</summary>
<table><thead><tr><th>Chaîne</th><th>Famille</th><th>Part</th><th>Apparitions</th><th>Apparitions de la chaîne</th>
<th>Données suffisantes</th><th>Personnes</th></tr></thead><tbody>{table_rows}</tbody></table>
</details></div></main>
<div id="tip" role="tooltip"></div>
<script>
const tip = document.getElementById('tip');
const esc = t => t.replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[c]);
document.querySelectorAll('.cell').forEach(el => {{
  el.addEventListener('mousemove', e => {{
    const d = JSON.parse(el.dataset.tip);
    tip.innerHTML = `<strong>${{esc(d.c)}}</strong><br>${{esc(d.f)}}<hr>` +
      `<strong>${{Math.round(d.p * 100)}} %</strong> des apparitions détectées (${{d.n}} sur ${{d.t}})` +
      (d.ok ? '' : '<br><em>Données insuffisantes</em>') +
      `<hr><span class="who">${{d.who.map(esc).join(', ')}}</span>`;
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
    ap.add_argument(
        "--min", type=int, default=5, help="apparitions minimales pour afficher une chaîne"
    )
    args = ap.parse_args()

    rows, names, period, n_channels = load(args.db, args.min)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build_html(rows, names, period, n_channels, args.min), encoding="utf-8")
    print(f"[ok] figure écrite : {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
