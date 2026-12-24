"""Figure: who said and voted what on a family of propositions, and when.

One panel per proposition, one row per person who spoke on it (coded statements),
with their statements (circles) and their votes on the linked roll calls (squares)
along time. Colour carries the direction (blue: pour, red: contre, grey: neutral);
the fill doubles it (filled: pour or contre; ring: sous conditions or abstention),
so the reading never relies on colour alone. Above the panels, the monthly share of
Assemblée speeches that mention the subject, with the events of the chronology on
the same themes. Below: the changes of position side by side, then group votes on
each linked roll call and every position as a table.

EXPERIMENTAL: coded by the assistant, to be reviewed. See
docs/methodologie/evolution_positions.md.

Usage:
  python analysis/graph_positions.py [--famille reconnaissance_faciale] [--out FILE]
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
DEBUT = date(2022, 7, 1)
POSITIONS = {
    "pour": "pour",
    "sous_conditions": "sous conditions",
    "abstention": "abstention",
    "contre": "contre",
}
EV_MIN_GAP, EV_LANES, EV_LANE_H = 14, 3, 13
# 16th-legislature groups -> the 17th-legislature group of the same main party, so
# that a family's votes of 2023 and 2025 line up in the same column
LEG16 = {"RE": "EPR", "LR": "DR", "ECOLO": "ECOS", "GDR-NUPES": "GDR", "LFI-NUPES": "LFI-NFP"}


def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def reference_url(rtype: str | None, ref: str | None) -> str | None:
    if not ref:
        return None
    if rtype in ("an_intervention", "an_seance"):  # CRSANR5L17S2025O1N029[#paragraph]
        uid = ref.split("#")[0]
        leg = uid[uid.index("L") + 1 : uid.index("S", uid.index("L"))]
        return f"https://www.assemblee-nationale.fr/dyn/{leg}/comptes-rendus/seance/{uid}"
    if rtype == "an_scrutin":  # VTANR5L17V2957: the first V is not the separator
        num = ref.split("V")[-1]
        leg = ref[ref.index("L") + 1 : ref.index("V", ref.index("L"))]
        return f"https://www.assemblee-nationale.fr/dyn/{leg}/scrutins/{num}"
    if rtype == "dila":
        return ref
    if rtype == "youtube":
        return f"https://www.youtube.com/watch?v={ref}"
    return None


def load(db: Path, famille: str) -> dict:
    con = duckdb.connect(str(db), read_only=True)
    q = lambda sql, p=None: con.execute(sql, p or []).fetchall()  # noqa: E731
    d = {
        "propositions": q(
            "select proposition_id, libelle, themes from positions_propositions "
            "where famille = ? order by proposition_id",
            [famille],
        ),
        "attention": q(
            """select mois::date, part, n_documents_famille, n_documents
               from mart_positions__attention_mois
               where famille = ? and source = 'an_seance' and mois >= ?
                 and mois < date_trunc('month', current_date)
               order by mois""",
            [famille, DEBUT],
        ),
        "positions": q(
            """select p.proposition_id, p.personne_id, p.personne, p.jour, p.source,
                      p.position, p.fonction, p.groupe, p.reference_type, p.reference,
                      p.extrait, p.note, p.par_delegation
               from int_positions as p
               inner join positions_propositions as pp using (proposition_id)
               where pp.famille = ? and exists (
                   select 1 from int_positions as q
                   where q.personne_id = p.personne_id
                     and q.proposition_id = p.proposition_id and q.source = 'parole')
               order by p.jour, p.source""",
            [famille],
        ),
        "changements": q(
            """select c.* from mart_positions__changements as c
               inner join positions_propositions as pp using (proposition_id)
               where pp.famille = ?
               order by c.meme_sequence, c.jour_apres""",
            [famille],
        ),
        "votes": q(
            """select ps.scrutin_uid, s.date_scrutin, ps.proposition_id, ps.objet, s.resultat,
                      p.groupe, p.position, count(*) as n
               from positions_scrutins as ps
               inner join positions_propositions as pp using (proposition_id)
               inner join stg_an__scrutins as s using (scrutin_uid)
               inner join int_positions as p
                   on p.source = 'vote' and p.reference = ps.scrutin_uid
               where pp.famille = ?
               group by all order by s.date_scrutin, p.groupe""",
            [famille],
        ),
    }
    d["familles"] = {
        e: (f, o) for e, f, o in q("select etiquette, famille, ordre from familles_politiques")
    }
    themes = {t for p in d["propositions"] for t in p[2].split("|")}
    d["evenements"] = [
        e
        for e in q(
            """select evenement_id, libelle, date_debut, themes, reference_type, reference,
                      reference_libelle
               from evenements where date_debut >= ? order by date_debut""",
            [DEBUT],
        )
        if themes & set(e[3].split("|"))
    ]
    con.close()
    return d


def build_html(d: dict, famille: str) -> str:
    m0 = DEBUT
    m1 = d["attention"][-1][0] if d["attention"] else date.today().replace(day=1)
    n_mois = (m1.year - m0.year) * 12 + m1.month - m0.month + 1

    def xpos(day: date) -> float:
        return ((day.year - m0.year) * 12 + day.month - m0.month + (day.day - 1) / 31) / n_mois

    width, left, right = 1100, 250, 20
    plot_w = width - left - right
    x = lambda day: left + xpos(day) * plot_w  # noqa: E731
    out: list[str] = []
    y = 30

    # year grid (drawn first, spans the whole figure; height fixed at the end)
    grid_at = len(out)
    out.append("")

    # attention band
    band_h = 70
    vmax = max((a[1] for a in d["attention"]), default=0) or 1
    out.append(
        f'<text class="rowlab" x="{left - 10}" y="{y + band_h / 2}" text-anchor="end">'
        "Attention en séance</text>"
        f'<text class="sub" x="{left - 10}" y="{y + band_h / 2 + 15}" text-anchor="end">'
        "part des interventions du mois</text>"
    )
    pts = [
        (x(m), y + band_h - (p / vmax) * (band_h - 22), m, p, n, t) for m, p, n, t in d["attention"]
    ]
    if pts:
        area = " ".join(f"L{px:.1f},{py:.1f}" for px, py, *_ in pts)
        out.append(
            f'<path class="area" d="M{pts[0][0]:.1f},{y + band_h} {area} '
            f'L{pts[-1][0]:.1f},{y + band_h} Z"/>'
            f'<path class="aline" d="M{" L".join(f"{px:.1f},{py:.1f}" for px, py, *_ in pts)}"/>'
        )
        for px, _py, m, p, n, t in pts:
            tip = {"k": "a", "m": m.strftime("%m/%Y"), "p": p, "n": n, "t": t}
            out.append(
                f'<rect class="hit" x="{px - 6:.1f}" y="{y}" width="12" height="{band_h}" '
                f"data-tip='{esc(json.dumps(tip))}'/>"
            )
    out.append(
        f'<line class="base" x1="{left}" x2="{left + plot_w}" y1="{y + band_h}" y2="{y + band_h}"/>'
    )
    # events on the band
    lanes = [float("-inf")] * EV_LANES
    ev_num = {e[0]: i + 1 for i, e in enumerate(d["evenements"])}
    for e in d["evenements"]:
        if e[2] > m1:
            continue
        ex = x(e[2])
        free = [k for k in range(EV_LANES) if ex - lanes[k] >= EV_MIN_GAP]
        lane = free[0] if free else min(range(EV_LANES), key=lanes.__getitem__)
        lanes[lane] = ex
        cy = y + 6 + lane * EV_LANE_H
        tip = {"k": "e", "n": ev_num[e[0]], "l": e[1], "d": e[2].strftime("%d/%m/%Y")}
        out.append(
            f"<g class=\"ev\" data-tip='{esc(json.dumps(tip))}'>"
            f'<line x1="{ex:.1f}" x2="{ex:.1f}" y1="{cy}" y2="{y + band_h}"/>'
            f'<circle cx="{ex:.1f}" cy="{cy}" r="6.5"/>'
            f'<text x="{ex:.1f}" y="{cy + 3.5}" text-anchor="middle">{ev_num[e[0]]}</text></g>'
        )
    y += band_h + 28

    # one panel per proposition, one row per person
    row_h = 24
    for prop_id, libelle, _themes in d["propositions"]:
        rows: dict[str, list] = {}
        for p in d["positions"]:
            if p[0] == prop_id:
                rows.setdefault(p[1], []).append(p)
        if not rows:
            continue
        out.append(f'<text class="panel" x="{left - 240}" y="{y}">{esc(libelle)}</text>')
        y += 14
        ordre = sorted(rows, key=lambda k: (min(r[3] for r in rows[k]), rows[k][0][2]))
        for i, pid in enumerate(ordre):
            items = rows[pid]
            yc = y + i * row_h + row_h / 2
            last = [r for r in items if r[4] == "parole"][-1]
            out.append(
                f'<line class="rowline" x1="{left}" x2="{left + plot_w}" y1="{yc}" y2="{yc}"/>'
                f'<text class="rowlab" x="{left - 10}" y="{yc + 4}" text-anchor="end">'
                f'{esc(items[0][2])} <tspan class="sub">{esc(last[7] or "gouv.")}</tspan></text>'
            )
            for r in items:
                px = x(r[3])
                tip = {
                    "k": "p", "who": r[2], "d": r[3].strftime("%d/%m/%Y"), "f": r[6],
                    "pos": POSITIONS[r[5]] if r[5] in POSITIONS else r[5],
                    "src": "déclaration en séance" if r[4] == "parole" else "vote",
                    "x": r[10], "n": r[11], "dl": bool(r[12]),
                }  # fmt: skip
                cls = f"m m-{r[5]}"
                if r[4] == "parole":
                    shape = f'<circle class="{cls}" cx="{px:.1f}" cy="{yc - 4.5}" r="5"/>'
                else:
                    shape = f'<rect class="{cls}" x="{px - 4.5:.1f}" y="{yc}" width="9" height="9" rx="1.5"/>'
                out.append(
                    f"<g data-tip='{esc(json.dumps(tip))}'>"
                    f'<rect class="hit" x="{px - 8:.1f}" y="{yc - 11}" width="16" height="22"/>'
                    f"{shape}</g>"
                )
        y += len(ordre) * row_h + 34

    height = y
    # year ticks
    grid = []
    for year in range(m0.year, m1.year + 1):
        dd = date(year, 1, 1)
        if dd < m0:
            continue
        gx = x(dd)
        grid.append(
            f'<line class="grid" x1="{gx:.1f}" x2="{gx:.1f}" y1="22" y2="{height - 20}"/>'
            f'<text class="tick" x="{gx + 3:.1f}" y="16">{year}</text>'
        )
    out[grid_at] = "".join(grid)
    svg = (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Positions dans le temps, '
        f"paroles et votes, sur fond d'attention au sujet\">{''.join(out)}</svg>"
    )

    # legend
    def glyph(pos: str, shape: str) -> str:
        if shape == "c":
            mark = f'<circle class="m m-{pos}" cx="8" cy="8" r="5"/>'
        else:
            mark = f'<rect class="m m-{pos}" x="3.5" y="3.5" width="9" height="9" rx="1.5"/>'
        return f'<svg width="16" height="16" aria-hidden="true">{mark}</svg>'

    legende = "".join(
        f'<span class="key">{glyph(k, "c")}{esc(v)}</span>' for k, v in POSITIONS.items()
    ) + (
        f'<span class="key">{glyph("pour", "c")} déclaration en séance</span>'
        f'<span class="key">{glyph("pour", "s")} vote</span>'
    )

    # changes side by side
    def cote(c: dict, s: str) -> str:
        u = reference_url(c[f"reference_type_{s}"], c[f"reference_{s}"])
        src = "déclaration" if c[f"source_{s}"] == "parole" else "vote"
        lien = f' · <a href="{esc(u)}">source</a>' if u else ""
        return (
            f'<div class="side"><div class="when">{c[f"jour_{s}"]:%d/%m/%Y} · {esc(c[f"fonction_{s}"])}</div>'
            f'<div><span class="pos pos-{esc(c[f"position_{s}"])}">'
            f"{esc(POSITIONS.get(c[f'position_{s}'], c[f'position_{s}']))}</span> ({src}){lien}</div>"
            f"<blockquote>{esc(c[f'extrait_{s}'])}</blockquote></div>"
        )

    cols = [
        "personne_id", "personne", "proposition_id", "type_changement", "jour_avant",
        "position_avant", "source_avant", "fonction_avant", "groupe_avant",
        "reference_type_avant", "reference_avant", "extrait_avant", "jour_apres",
        "position_apres", "source_apres", "fonction_apres", "groupe_apres",
        "reference_type_apres", "reference_apres", "extrait_apres", "n_jours",
        "changement_fonction", "changement_groupe", "meme_sequence", "par_delegation",
        "evenements_intervalle",
    ]  # fmt: skip
    libs = {p[0]: p[1] for p in d["propositions"]}

    def carte(row) -> str:
        c = dict(zip(cols, row, strict=True))
        drapeaux = [
            f"{c['n_jours']} jours d'écart",
            *(["changement de groupe"] if c["changement_groupe"] else []),
            *(["changement de fonction"] if c["changement_fonction"] else []),
            *(["vote par délégation"] if c["par_delegation"] else []),
        ]
        ev = (
            f'<div class="ev-entre">Entre les deux : {esc(c["evenements_intervalle"])}</div>'
            if c["evenements_intervalle"]
            else ""
        )
        return (
            f'<div class="change"><div class="who"><strong>{esc(c["personne"])}</strong> · '
            f"{esc(c['type_changement'].replace('inflechissement', 'infléchissement'))} · "
            f'<span class="ref">{esc(libs.get(c["proposition_id"], ""))}</span></div>'
            f'<div class="sides">{cote(c, "avant")}{cote(c, "apres")}</div>'
            f'<div class="ref">{esc(" · ".join(drapeaux))}</div>{ev}</div>'
        )

    principaux = [r for r in d["changements"] if not r[cols.index("meme_sequence")]]
    sequence = [r for r in d["changements"] if r[cols.index("meme_sequence")]]

    # group votes per roll call
    def famille_de(grp: str | None) -> tuple[int, str]:
        f = d["familles"].get(LEG16.get(grp or "", grp or ""))
        return (f[1], f[0]) if f else (99, grp or "?")

    groupes = sorted({famille_de(v[5]) for v in d["votes"]})
    par_scrutin: dict[str, dict] = {}
    for uid, jour, _prop, objet, res, grp, pos, n in d["votes"]:
        s = par_scrutin.setdefault(uid, {"jour": jour, "objet": objet, "res": res, "g": {}})
        cell = s["g"].setdefault(famille_de(grp)[1], {})
        cell[pos] = cell.get(pos, 0) + n

    def cellule(g: dict | None) -> str:
        if not g:
            return "<td></td>"
        parts = [f"{g[k]} {POSITIONS[k]}" for k in POSITIONS if g.get(k)]
        return f"<td>{'<br>'.join(esc(x) for x in parts)}</td>"

    votes_rows = "".join(
        f'<tr><td>{s["jour"]:%d/%m/%Y}</td><td><a href="{esc(reference_url("an_scrutin", uid))}">'
        f"{esc(s['objet'])}</a> ({esc(s['res'])})</td>"
        + "".join(cellule(s["g"].get(g)) for _o, g in groupes)
        + "</tr>"
        for uid, s in par_scrutin.items()
    )
    table_rows = "".join(
        f"<tr><td>{esc(p[2])}</td><td>{p[3]:%d/%m/%Y}</td><td>{esc(p[0])}</td>"
        f"<td>{esc(POSITIONS.get(p[5], p[5]))}</td><td>{esc(p[4])}</td><td>{esc(p[6])}</td>"
        f"<td>{esc(p[10])}</td></tr>"
        for p in d["positions"]
    )
    ev_list = "".join(
        f"<li><strong>{ev_num[e[0]]}.</strong> {e[2]:%d/%m/%Y} — {esc(e[1])}</li>"
        for e in d["evenements"]
        if e[2] <= m1
    )

    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Évolution des positions : {esc(famille.replace("_", " "))} (expérimental)</title>
<style>
:root {{ --surface:#ffffff; --page:#f9f9f9; --ink:#191919; --ink2:#666666; --rule:#e5e5e5;
  --pour:#257de0; --contre:#ec4647; --neutre:#8a8a8a; --area:#191919; }}
@media (prefers-color-scheme: dark) {{
  :root {{ --surface:#191919; --page:#0b0b0b; --ink:#efefef; --ink2:#9c9c9c; --rule:#333;
    --pour:#338ced; --contre:#eb6263; --neutre:#9a9a9a; --area:#efefef; }}
}}
body {{ margin:0; background:var(--page); color:var(--ink);
  font:14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }}
main {{ max-width:1200px; margin:0 auto; padding:24px; }}
.card {{ background:var(--surface); border-radius:8px; padding:20px 24px; }}
h1 {{ font-size:20px; margin:0 0 4px; }} h2 {{ font-size:15px; margin:22px 0 8px; }}
.badge {{ display:inline-block; font-size:12px; padding:1px 8px; border-radius:10px;
  border:1px solid var(--ink2); color:var(--ink2); margin-left:8px; vertical-align:2px; }}
.lede, .note, .ref, .sub {{ color:var(--ink2); fill:var(--ink2); }}
.chart svg {{ width:100%; height:auto; display:block; }}
.tick {{ font-size:12px; fill:var(--ink2); }} .rowlab {{ font-size:12.5px; fill:var(--ink); }}
.sub {{ font-size:11px; }} .panel {{ font-size:13px; font-weight:600; fill:var(--ink); }}
.grid {{ stroke:var(--rule); stroke-width:1; }} .base {{ stroke:var(--rule); }}
.rowline {{ stroke:var(--rule); stroke-width:1; stroke-dasharray:2 3; }}
.area {{ fill:var(--area); opacity:.08; }} .aline {{ fill:none; stroke:var(--ink2); stroke-width:1.5; }}
.hit {{ fill:transparent; }}
.m {{ stroke-width:2; }}
.m-pour {{ fill:var(--pour); stroke:var(--surface); stroke-width:1.5; }}
.m-contre {{ fill:var(--contre); stroke:var(--surface); stroke-width:1.5; }}
.m-sous_conditions {{ fill:var(--surface); stroke:var(--pour); }}
.m-abstention {{ fill:var(--surface); stroke:var(--neutre); }}
.ev line {{ stroke:var(--ink); stroke-width:1; stroke-dasharray:3 3; opacity:.45; }}
.ev circle {{ fill:var(--surface); stroke:var(--ink); stroke-width:1.5; }}
.ev text {{ font-size:10px; fill:var(--ink); font-weight:600; }}
.legend {{ display:flex; gap:16px; margin:12px 0 4px; color:var(--ink2); font-size:13px; flex-wrap:wrap; }}
.key {{ display:inline-flex; align-items:center; gap:6px; }}
#tip {{ position:fixed; pointer-events:none; background:var(--surface); color:var(--ink);
  border:1px solid var(--rule); border-radius:6px; padding:8px 10px; font-size:13px;
  box-shadow:0 2px 8px rgba(0,0,0,.15); display:none; max-width:380px; }}
.change {{ border-top:1px solid var(--rule); padding:12px 0; }}
.sides {{ display:grid; grid-template-columns:1fr 1fr; gap:20px; margin:6px 0; }}
.when {{ color:var(--ink2); font-size:12.5px; }}
blockquote {{ margin:4px 0 0; padding-left:10px; border-left:2px solid var(--rule); font-size:13px; }}
.pos {{ font-weight:600; }} .pos-pour, .pos-sous_conditions {{ color:var(--pour); }}
.pos-contre {{ color:var(--contre); }} .pos-abstention {{ color:var(--ink2); }}
.ev-entre {{ font-size:12.5px; color:var(--ink2); margin-top:4px; }}
ol {{ padding-left:0; list-style:none; columns:2; column-gap:32px; font-size:13px; }}
a {{ color:inherit; }}
table {{ border-collapse:collapse; font-size:12px; margin-top:8px; }}
.votes td:nth-child(2) {{ min-width:280px; }} .votes td:nth-child(n+3) {{ white-space:nowrap; }}
th, td {{ padding:3px 8px; border-bottom:1px solid var(--rule); text-align:left; vertical-align:top; }}
details {{ margin-top:16px; }}
</style></head><body><main><div class="card">
<h1>Reconnaissance faciale et vidéosurveillance algorithmique : qui a dit et voté quoi, et quand<span class="badge">expérimental</span></h1>
<p class="lede">Une ligne par personne qui s'est exprimée en séance sur la proposition. Ronds :
déclarations codées (citation exacte au survol) ; carrés : votes sur les scrutins rattachés,
traduits en position sur la proposition (voter la suppression d'un article compte comme
« contre »). Le codebook distingue trois propositions que le débat confond. De {m0:%m/%Y} à {m1:%m/%Y}.</p>
<div class="legend">{legende}</div>
<div class="chart">{svg}</div>
<p class="note"><strong>Lecture.</strong> Un changement de position n'est pas une incohérence :
la fonction, le texte, le contexte ou l'information ont pu changer. Codage par l'assistant,
<strong>à relire</strong>. Les ministres ne votent pas : leurs positions viennent de leurs
déclarations. Le Sénat et les interviews ne sont pas encore dans le corpus.</p>
<h2>Changements de position</h2>
{"".join(carte(r) for r in principaux) or '<p class="note">Aucun.</p>'}
<details><summary>Changements dans un même débat (moins de 7 jours) : {len(sequence)}</summary>
<p class="note">Souvent un vote sur un amendement de suppression puis sur l'article, ou une
déclaration puis un vote : à lire avec prudence (votes par délégation signalés).</p>
{"".join(carte(r) for r in sequence)}</details>
<h2>Votes par famille politique sur les scrutins rattachés</h2>
<p class="note">Nombre de députés, en position sur la proposition (pas en sens du vote : voter
la suppression de l'article compte comme « contre »). Les groupes de la 16e législature sont
rangés avec le groupe de la 17e du même parti (RE avec Renaissance, LR avec LR, ECOLO avec les
Écologistes, GDR-NUPES avec le PCF, LFI-NUPES avec LFI).</p>
<div style="overflow-x:auto"><table class="votes"><thead><tr><th>Date</th><th>Scrutin</th>
{"".join(f"<th>{esc(g)}</th>" for _o, g in groupes)}</tr></thead><tbody>{votes_rows}</tbody></table></div>
<h2>Événements (même thèmes)</h2>
<ol>{ev_list}</ol>
<p class="note">Sources : Assemblée nationale (comptes rendus et scrutins, open data, Licence
Ouverte), DILA (fonctions des membres du gouvernement d'après vie-publique.fr). Méthode :
docs/methodologie/evolution_positions.md ; codebook : codebooks/{esc(famille)}.md.
Généré le {date.today():%d/%m/%Y}.</p>
<details><summary>Voir toutes les positions en tableau</summary>
<table><thead><tr><th>Personne</th><th>Date</th><th>Proposition</th><th>Position</th><th>Source</th>
<th>Fonction</th><th>Extrait</th></tr></thead><tbody>{table_rows}</tbody></table></details>
</div></main>
<div id="tip" role="tooltip"></div>
<script>
const tip = document.getElementById('tip');
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[c]);
document.querySelectorAll('[data-tip]').forEach(el => {{
  el.addEventListener('mousemove', e => {{
    const d = JSON.parse(el.dataset.tip);
    if (d.k === 'a') tip.innerHTML = `<strong>${{esc(d.m)}}</strong> : ${{(d.p * 100).toFixed(2)}} % des interventions (${{d.n}} sur ${{d.t}})`;
    else if (d.k === 'e') tip.innerHTML = `<strong>${{d.n}}. ${{esc(d.l)}}</strong><br>${{esc(d.d)}}`;
    else tip.innerHTML = `<strong>${{esc(d.who)}}</strong> · ${{esc(d.d)}}<br>${{esc(d.f)}}<br>`
      + `<strong>${{esc(d.pos)}}</strong> (${{esc(d.src)}}${{d.dl ? ', par délégation' : ''}})<br>`
      + `<span style="opacity:.8">${{esc(d.x)}}</span>` + (d.n ? `<br><em>${{esc(d.n)}}</em>` : '');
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
    ap.add_argument("--famille", default="reconnaissance_faciale")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    out = args.out or ROOT / "data" / "out" / f"positions_{args.famille}.html"
    d = load(args.db, args.famille)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_html(d, args.famille), encoding="utf-8")
    print(f"[ok] figure écrite : {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
