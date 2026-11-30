"""Figure (QW1): agreement between parliamentary groups, amendments vs final votes.

Reads mart_vote_accord_groupes and writes a self-contained HTML/SVG page
(no plotting dependency) with two heatmaps sharing one sequential scale,
a hover tooltip (rate, 95 % CI, number of common roll calls), a table view and
a dark mode. Cells below the data-sufficiency threshold are hatched.

Group order is data-driven (first singular vector of the "all types" agreement
matrix), not a left-right axis chosen by us. EXPERIMENTAL indicator: see
docs/methodologie/cohesion_accord_groupes.md.

Usage:
  python analysis/graph_accord_groupes.py [--out data/out/accord_groupes.html]
"""

from __future__ import annotations

import argparse
import html
import json
from datetime import date
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.duckdb"
OUT_PATH = ROOT / "data" / "out" / "accord_groupes.html"

PANELS = [
    ("amendement", "Votes sur des amendements"),
    ("ensemble", "Votes sur l'ensemble d'un texte"),
]

# Sequential blue ramp (dataviz reference palette, steps 100 -> 700).
RAMP = [
    "#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced",
    "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e",
]  # fmt: skip


def ramp_color(value: float, ramp: list[str]) -> str:
    """Linear interpolation along the ramp for value in [0, 1]."""
    value = min(max(value, 0.0), 1.0)
    pos = value * (len(ramp) - 1)
    i = min(int(pos), len(ramp) - 2)
    t = pos - i
    a = [int(ramp[i][k : k + 2], 16) for k in (1, 3, 5)]
    b = [int(ramp[i + 1][k : k + 2], 16) for k in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b, strict=True))


def load(db: Path):
    con = duckdb.connect(str(db), read_only=True)
    rows = con.execute("""
        select type_scrutin, groupe_a_label, groupe_b_label, n_communs, taux_accord,
               taux_accord_ic95_bas, taux_accord_ic95_haut, donnees_suffisantes
        from mart_vote_accord_groupes
    """).fetchall()
    counts = dict(
        con.execute(
            "select type_scrutin, count(*) from int_an__scrutins_types group by 1"
        ).fetchall()
    )
    period = con.execute(
        "select min(date_scrutin), max(date_scrutin) from stg_an__scrutins"
    ).fetchone()
    # Full group names for the tooltip (the source only gives "UDR" for the
    # 2024-2025 group, in which case no separate full name is shown).
    names = {
        label: full
        for label, short, full in con.execute(
            "select groupe_label, libelle_abrege, libelle from int_an__groupes"
        ).fetchall()
        if full and full != short
    }
    con.close()
    return rows, counts, period, names


def order_groups(rows) -> list[str]:
    labels = sorted({r[1] for r in rows} | {r[2] for r in rows})
    idx = {g: i for i, g in enumerate(labels)}
    m = np.full((len(labels), len(labels)), np.nan)
    for t, a, b, _n, p, *_ in rows:
        if t == "tous":
            m[idx[a], idx[b]] = m[idx[b], idx[a]] = p
    np.fill_diagonal(m, 1.0)
    m = np.where(np.isnan(m), np.nanmean(m), m)
    m = m - m.mean(axis=0)
    u, _s, _vt = np.linalg.svd(m)
    score = u[:, 0]
    # Sign of a singular vector is arbitrary: fix it so the order is reproducible.
    if score[np.argmax(np.abs(score))] < 0:
        score = -score
    return [labels[i] for i in np.argsort(score)]


def build_html(rows, counts, period, groups, names: dict[str, str]) -> str:
    cell, gap, left, top = 34, 2, 190, 150
    size = len(groups) * cell
    data = {(t, a, b): r for r in rows for t, a, b in [(r[0], r[1], r[2]), (r[0], r[2], r[1])]}

    def panel(type_scrutin: str, title: str) -> str:
        out = [
            f'<figure class="panel"><figcaption><strong>{html.escape(title)}</strong>'
            f'<span class="sub">{counts.get(type_scrutin, 0):,} scrutins'.replace(",", " ")
            + "</span></figcaption>",
            f'<svg viewBox="0 0 {left + size + 10} {top + size + 10}" role="img" '
            f'aria-label="{html.escape(title)} : taux d\'accord entre groupes">',
        ]
        for i, g in enumerate(groups):
            y = top + i * cell + cell / 2
            x = left + i * cell + cell / 2
            out.append(
                f'<text class="tick" x="{left - 8}" y="{y + 4}" text-anchor="end">{html.escape(g)}</text>'
            )
            out.append(
                f'<text class="tick" transform="translate({x + 4},{top - 8}) rotate(-60)">{html.escape(g)}</text>'
            )
        for i, gi in enumerate(groups):
            for j, gj in enumerate(groups):
                x, y = left + j * cell, top + i * cell
                if i == j:
                    continue
                r = data.get((type_scrutin, gi, gj))
                if r is None:
                    continue
                _t, _a, _b, n, p, lo, hi, ok = r
                tip = json.dumps(
                    {
                        "a": gi,
                        "b": gj,
                        "na": names.get(gi, ""),
                        "nb": names.get(gj, ""),
                        "p": p,
                        "lo": lo,
                        "hi": hi,
                        "n": n,
                        "ok": ok,
                        "type": title,
                    }
                )
                fill = f"var(--c{round(p * 100)})" if ok else "url(#hatch)"
                out.append(
                    f'<rect class="cell" x="{x + gap / 2}" y="{y + gap / 2}" width="{cell - gap}" '
                    f'height="{cell - gap}" rx="4" fill="{fill}" data-tip=\'{html.escape(tip)}\'/>'
                )
        out.append("</svg></figure>")
        return "".join(out)

    css_vars_light = "".join(f"--c{k}:{ramp_color(k / 100, RAMP)};" for k in range(101))
    css_vars_dark = "".join(f"--c{k}:{ramp_color(k / 100, RAMP[::-1])};" for k in range(101))
    legend_stops_light = "".join(
        f'<stop offset="{k}%" stop-color="{ramp_color(k / 100, RAMP)}"/>' for k in range(0, 101, 10)
    )
    legend_stops_dark = "".join(
        f'<stop offset="{k}%" stop-color="{ramp_color(k / 100, RAMP[::-1])}"/>'
        for k in range(0, 101, 10)
    )

    table_rows = "".join(
        f"<tr><td>{html.escape(t)}</td><td>{html.escape(a)}</td><td>{html.escape(b)}</td>"
        f"<td>{p:.0%}</td><td>{lo:.0%} – {hi:.0%}</td><td>{n}</td>"
        f"<td>{'oui' if ok else 'non'}</td></tr>"
        for t, a, b, n, p, lo, hi, ok in sorted(rows, key=lambda r: (r[0], r[1], r[2]))
        if t in {"amendement", "ensemble", "tous"}
    )

    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Accord entre groupes à l'Assemblée nationale (expérimental)</title>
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
main {{ max-width:1100px; margin:0 auto; padding:24px; }}
.card {{ background:var(--surface); border-radius:8px; padding:20px 24px; }}
h1 {{ font-size:20px; margin:0 0 4px; }}
.badge {{ display:inline-block; font-size:12px; padding:1px 8px; border-radius:10px;
  border:1px solid var(--ink2); color:var(--ink2); margin-left:8px; vertical-align:2px; }}
.lede, .sub, figcaption .sub, .note {{ color:var(--ink2); }}
.panels {{ display:flex; flex-wrap:wrap; gap:16px; }}
.panel {{ margin:0; flex:1 1 440px; }}
figcaption {{ display:flex; gap:10px; align-items:baseline; margin:12px 0 0; }}
.panel svg {{ width:100%; height:auto; display:block; }}
.tick {{ font-size:12px; fill:var(--ink2); }}
.cell {{ stroke:none; }} .cell:hover {{ stroke:var(--ink); stroke-width:2; }}
#tip hr {{ border:0; border-top:1px solid var(--rule); margin:6px 0; }}
#tip .full {{ color:var(--ink2); }}
#tip {{ position:fixed; pointer-events:none; background:var(--surface); color:var(--ink);
  border:1px solid var(--rule); border-radius:6px; padding:8px 10px; font-size:13px;
  box-shadow:0 2px 8px rgba(0,0,0,.15); display:none; max-width:280px; }}
.legend {{ display:flex; align-items:center; gap:10px; margin:12px 0 4px; color:var(--ink2); font-size:12px; }}
table {{ border-collapse:collapse; font-size:12px; margin-top:8px; }}
th, td {{ padding:3px 10px; border-bottom:1px solid var(--rule); text-align:left; }}
td:nth-child(n+4) {{ font-variant-numeric:tabular-nums; }}
details {{ margin-top:16px; }}
</style></head><body><main><div class="card">
<h1>Accord entre groupes à l'Assemblée nationale<span class="badge">expérimental</span></h1>
<p class="lede">Part des scrutins communs où les positions majoritaires de deux groupes sont identiques
(pour, contre ou abstention). 17<sup>e</sup> législature, du {period[0]:%d/%m/%Y} au {period[1]:%d/%m/%Y}.</p>
<div class="legend">0 %
<svg width="220" height="12" aria-hidden="true">
<defs><linearGradient id="gl">{legend_stops_light}</linearGradient>
<linearGradient id="gd">{legend_stops_dark}</linearGradient></defs>
<rect class="legend-light" width="220" height="12" rx="3" fill="url(#gl)"/>
<rect class="legend-dark" width="220" height="12" rx="3" fill="url(#gd)"/></svg>
100 % d'accord
<svg width="14" height="14" aria-hidden="true"><rect width="14" height="14" rx="3" fill="url(#hatch)"/></svg>
moins de 30 scrutins communs (données insuffisantes)</div>
<svg width="0" height="0" style="position:absolute"><defs>
<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
<rect width="6" height="6" fill="var(--surface)"/><line x1="0" y1="0" x2="0" y2="6" stroke="var(--hatch)" stroke-width="2"/>
</pattern></defs></svg>
<div class="panels">{"".join(panel(t, title) for t, title in PANELS)}</div>
<p class="note">Lecture : plus une case est proche de l'extrémité « 100 % » de la légende, plus les deux groupes
ont souvent eu la même position majoritaire. Ce n'est pas une mesure de proximité idéologique : un vote dépend aussi de la discipline de
groupe, de la tactique parlementaire et du contenu du texte. Les groupes sont ordonnés d'après les données
(première composante de la matrice d'accord tous scrutins confondus), pas selon un axe gauche-droite.
Un groupe ne compte sur un scrutin que si au moins 3 de ses membres ont exprimé un vote ; les égalités
internes et les motions de censure sont exclues. Une case vide signale deux groupes sans scrutin commun (les deux UDR se succèdent).
Survolez une case pour l'intervalle de confiance à 95 %.</p>
<p class="note">Source : Assemblée nationale, open data (Licence Ouverte / Etalab). Méthode :
docs/methodologie/cohesion_accord_groupes.md. Généré le {date.today():%d/%m/%Y}.</p>
<details><summary>Voir les données en tableau</summary>
<table><thead><tr><th>Type</th><th>Groupe A</th><th>Groupe B</th><th>Accord</th><th>IC 95 %</th>
<th>Scrutins communs</th><th>Données suffisantes</th></tr></thead><tbody>{table_rows}</tbody></table>
</details></div></main>
<div id="tip" role="tooltip"></div>
<script>
const tip = document.getElementById('tip');
const pct = v => Math.round(v * 100) + ' %';
const esc = t => t.replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[c]);
const grp = (label, name) => `<strong>${{esc(label)}}</strong>` +
  (name ? ` <span class="full">${{esc(name)}}</span>` : '');
document.querySelectorAll('.cell').forEach(el => {{
  el.addEventListener('mousemove', e => {{
    const d = JSON.parse(el.dataset.tip);
    tip.innerHTML = grp(d.a, d.na) + '<br>' + grp(d.b, d.nb) +
      `<hr>${{esc(d.type)}}<br>` +
      `Accord : <strong>${{pct(d.p)}}</strong> (IC 95 % : ${{pct(d.lo)}} – ${{pct(d.hi)}})<br>` +
      `${{d.n}} scrutins communs` + (d.ok ? '' : '<br><em>Données insuffisantes</em>');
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

    rows, counts, period, names = load(args.db)
    groups = order_groups(rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build_html(rows, counts, period, groups, names), encoding="utf-8")
    print(f"[ok] ordre des groupes : {', '.join(groups)}")
    print(f"[ok] figure écrite : {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
