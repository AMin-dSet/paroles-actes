// One page, one theme at a time. Data come as scripts (donnees/*.js calling window.PA),
// written by analysis/construire_site.py. Nothing is computed here beyond sums for the
// "ensemble" line: shares, intervals and distinctive words come from the dbt marts.
// All texts go through textContent / text nodes (titles are third-party data).
"use strict";

(() => {
  const MAX_FACE = 4; // actors side by side
  const MIN_PAS = { famille: 30, personne: 20 }; // passages in a month / quarter to draw its share
  const L_POINT = 220; // width of the share plot, px

  const $ = (id) => document.getElementById(id);
  const etat = { theme: null, leg: "leg17", medias: null, groupes: null, personnes: null, ajouts: [] };
  const cache = {};
  let ix = null; // index data
  let th = null; // current theme data

  // ---------- helpers ----------
  const SVG = "http://www.w3.org/2000/svg";
  function h(tag, attrs, ...enfants) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    el.append(...enfants.flat().filter((x) => x !== null && x !== undefined));
    return el;
  }
  function s(tag, attrs, ...enfants) {
    const el = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
    el.append(...enfants.flat());
    return el;
  }
  const nf = new Intl.NumberFormat("fr-FR");
  const nombre = (n) => nf.format(n);
  const pct = (p, d = 1) => new Intl.NumberFormat("fr-FR", {
    style: "percent", minimumFractionDigits: d, maximumFractionDigits: d }).format(p);
  // "2,5 %" or "10 %": no useless decimal, for axes and legends
  const pctRond = (p) => new Intl.NumberFormat("fr-FR", { style: "percent", maximumFractionDigits: p < 0.01 ? 2 : 1 }).format(p);
  const premier = (texte) => texte.replace(/^1 /, "1er ");
  const jour = (iso) => new Date(iso + "T12:00:00");
  const dateLongue = (iso) => premier(jour(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" }));
  const dateCourte = (iso) => premier(jour(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short" }));
  const moisLong = (iso) => jour(iso).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
  const trimestre = (iso) => `${Math.floor(jour(iso).getMonth() / 3) + 1}${iso.slice(5, 7) === "01" ? "er" : "e"} trimestre ${iso.slice(0, 4)}`;
  const pluriel = (n, mot) => `${nombre(n)} ${mot}${n > 1 ? "s" : ""}`;
  const hote = (url) => { try { return new URL(url).protocol.startsWith("http") ? url : null; } catch { return null; } };
  const lien = (url, texte) => (hote(url) ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, texte) : texte);

  const { montrer, cacher, survol, vignette, avecLogo } = Bulle; // bulle.js

  // ---------- state in the address, so that a comparison can be shared ----------
  function lireAdresse() {
    const p = new URLSearchParams(location.hash.slice(1));
    if (!p.has("theme")) return false;
    const liste = (k) => (p.get(k) ? p.get(k).split("|") : null);
    if (ix.themes.some((t) => t.id === p.get("theme"))) etat.theme = p.get("theme");
    if (["leg16", "leg17"].includes(p.get("leg"))) etat.leg = p.get("leg");
    etat.medias = liste("medias")?.filter((m) => ix.medias[m]) || null;
    etat.groupes = liste("groupes")?.filter((g) => ix.familles.includes(g)) || null;
    etat.personnes = liste("personnes")?.filter((x) => ix.personnes[x]) || null;
    etat.ajouts = [...(etat.personnes || [])];
    return true;
  }
  function ecrireAdresse() {
    const p = new URLSearchParams({ theme: etat.theme, leg: etat.leg });
    for (const k of ["medias", "groupes", "personnes"]) if (etat[k]) p.set(k, etat[k].join("|"));
    history.replaceState(null, "", `#${p}`);
  }

  // ---------- access to the theme's data ----------
  const ac = (type, id, per) => th.acteurs[`${type}|${id}|${per}`];
  const nomMedia = (id) => ix.medias[id]?.nom || id;
  const nomPersonne = (id) => ix.personnes[id]?.[0] || id;
  // label of a person: known family or party; ministers without one are a group of their own
  const famillePersonne = (id) => {
    const [, famille, fonction] = ix.personnes[id] || [];
    if (famille && famille !== "non classé") return famille;
    return (fonction || "").includes("membre du gouvernement") ? "Gouvernement" : "non classé";
  };
  const etiquette = (id) => {
    const f = famillePersonne(id);
    return f === "Gouvernement" ? "Gouvernement, étiquette inconnue" : f === "non classé" ? "étiquette inconnue" : f;
  };
  const etiquettes = () => ["Gouvernement", ...ix.partis];

  // ---------- names that show a portrait or a logo when pointed at ----------
  const survolPersonne = (el, id) => survol(el, () => [nomPersonne(id), avecLogo("parti", famillePersonne(id), etiquette(id)), ix.personnes[id]?.[2]],
    { type: "personne", id, nom: nomPersonne(id) });
  const survolGroupe = (el, id) => survol(el, [id], { type: "parti", id, nom: id });
  const personne = (id) => survolPersonne(h("span", { class: "nom", tabindex: "0" }, nomPersonne(id)), id);
  const VUES = {
    medias: { type: "media", per: () => "presse", nom: nomMedia, unite: "article" },
    groupes: { type: "famille", per: () => etat.leg, nom: (id) => id, unite: "passage" },
    personnes: { type: "personne", per: () => etat.leg, nom: nomPersonne, unite: "passage" },
  };
  const acteur = (vue, id) => ac(VUES[vue].type, id, VUES[vue].per());

  const plusGrand = (ids, n, valeur) => ids.filter((i) => valeur(i) > 0)
    .sort((a, b) => valeur(b) - valeur(a) || (a < b ? -1 : 1)).slice(0, n);

  // default comparison: a rule, the same for every theme, stated on the page
  function choixParDefaut(vue) {
    const n = (id) => acteur(vue, id)?.n || 0;
    if (vue === "medias") return plusGrand(Object.keys(ix.medias), MAX_FACE, n);
    if (vue === "groupes") return plusGrand(ix.familles.filter((f) => f !== "Gouvernement"), MAX_FACE, n);
    return choixParDefaut("groupes").map((f) => personnesDeFamille(f)[0]).filter(Boolean);
  }
  const choisis = (vue) => etat[vue] || choixParDefaut(vue);

  // per family: the person most named in the press on the theme (2 articles or more),
  // and the one who speaks most about it in the sittings
  function personnesDeFamille(f) {
    const deF = (ids) => ids.filter((i) => famillePersonne(i) === f);
    const presse = plusGrand(deF(Object.keys(th.presse)), 1, (i) => (th.presse[i].n >= 2 ? th.presse[i].n : 0));
    const seance = plusGrand(deF(idsSeance()), 1, (i) => ac("personne", i, etat.leg).n);
    return [...new Set([...presse, ...seance])];
  }
  const idsSeance = () => Object.keys(th.acteurs)
    .filter((k) => k.startsWith("personne|") && k.endsWith(etat.leg) && th.acteurs[k].ok)
    .map((k) => k.split("|")[1]);
  function lignesPersonnes() {
    const ids = etiquettes().flatMap((f) => personnesDeFamille(f));
    const autres = [...etat.ajouts, ...choisis("personnes")].filter((i) => !ids.includes(i));
    const rang = (i) => { return etiquettes().indexOf(famillePersonne(i)); };
    return [...new Set([...ids, ...autres])].sort((a, b) => rang(a) - rang(b) || nomPersonne(a).localeCompare(nomPersonne(b), "fr"));
  }

  function basculer(vue, id) {
    const liste = [...choisis(vue)];
    const i = liste.indexOf(id);
    if (i >= 0) liste.splice(i, 1);
    else { if (liste.length >= MAX_FACE) liste.shift(); liste.push(id); }
    etat[vue] = liste;
    cacher();
    ecrireAdresse();
    dessinerVue(vue);
    $(`table-${vue}`).querySelector(`[data-id="${CSS.escape(id)}"]`)?.focus();
  }

  // ---------- 1. chronology ----------
  const PANNEAUX = ["an_seance", "dila", "youtube"];
  const numMois = (iso) => +iso.slice(0, 4) * 12 + +iso.slice(5, 7) - 1;
  const isoMois = (m) => `${Math.floor(m / 12)}-${String((m % 12) + 1).padStart(2, "0")}-01`;

  function echelle(max) { // round top of axis
    const base = 10 ** Math.floor(Math.log10(max || 0.01));
    return [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].map((k) => k * base).find((v) => v >= max * 0.999);
  }

  function dessinerChrono() {
    const boite = $("chrono");
    const panneaux = PANNEAUX.filter((p) => th.chrono[p].length);
    const tous = panneaux.flatMap((p) => th.chrono[p].map((d) => numMois(d[0])));
    if (!tous.length) return boite.replaceChildren(h("p", { class: "rien" }, "Aucune donnée pour ce thème."));
    const m0 = Math.min(...tous);
    const m1 = Math.max(...tous);
    const W = Math.max(300, boite.clientWidth - 40);
    const g = 44;
    const dr = 10;
    const larg = W - g - dr;
    const x = (m) => g + ((m - m0) / Math.max(1, m1 - m0)) * larg;
    const evs = th.evenements.filter((e) => numMois(e.debut) >= m0 && numMois(e.debut) <= m1);
    const xEv = (e) => Math.min(g + larg, x(numMois(e.debut) + (+e.debut.slice(8, 10) - 1) / 31));

    // event numbers: close ones go down one lane
    const couloirs = [];
    const places = evs.map((e) => {
      let k = couloirs.findIndex((fin) => xEv(e) - fin >= 19);
      if (k < 0) { couloirs.push(0); k = couloirs.length - 1; }
      couloirs[k] = xEv(e);
      return k;
    });
    const haut = couloirs.length ? couloirs.length * 19 + 12 : 4;
    const hp = 88;
    const ecart = 48;
    const H = haut + panneaux.length * (hp + ecart) + 8;
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img",
      "aria-label": `Part mensuelle des documents mentionnant ${th.nom}, par source, avec les événements` });

    const bas = haut + panneaux.length * (hp + ecart) - 6;
    const groupesEv = evs.map((e, i) => {
      const gx = xEv(e);
      const cy = 9 + places[i] * 19;
      const n = th.evenements.indexOf(e) + 1;
      return s("g", { class: "ev", "data-ev": n },
        s("line", { x1: gx, x2: gx, y1: cy + 8, y2: bas }),
        s("circle", { cx: gx, cy, r: 8 }), s("text", { x: gx, y: cy + 3.8 }, String(n)));
    });
    svg.append(...groupesEv);

    const ticks = [];
    for (let a = Math.ceil(m0 / 12); a * 12 <= m1; a++) ticks.push(a * 12);
    const ys = {};
    panneaux.forEach((p, i) => {
      const y0 = haut + i * (hp + ecart) + 22;
      const pts = th.chrono[p].map((d) => [numMois(d[0]), d[2] ? d[1] / d[2] : 0]);
      const max = echelle(Math.max(...pts.map((d) => d[1]), 0.001));
      const y = (v) => y0 + hp - (v / max) * hp;
      ys[p] = y;
      svg.append(s("text", { class: "titre-panneau", x: g, y: y0 - 8 }, ix.sources[p]));
      for (const v of [0, max / 2, max]) {
        svg.append(s("line", { class: v ? "grille" : "base", x1: g, x2: g + larg, y1: y(v), y2: y(v) }),
          s("text", { class: "grad", x: g - 7, y: y(v) + 4, "text-anchor": "end" }, pctRond(v)));
      }
      // the line breaks where a month has no data
      const morceaux = [];
      pts.forEach((d, j) => {
        if (!j || d[0] - pts[j - 1][0] > 1) morceaux.push([]);
        morceaux.at(-1).push(d);
      });
      for (const m of morceaux) {
        const tr = m.map((d) => `${x(d[0]).toFixed(1)},${y(d[1]).toFixed(1)}`);
        svg.append(s("path", { class: "aire", d: `M${x(m[0][0])},${y(0)}L${tr.join("L")}L${x(m.at(-1)[0])},${y(0)}Z` }));
        svg.append(m.length > 1 ? s("path", { class: "courbe", d: `M${tr.join("L")}` })
          : s("circle", { class: "point", cx: x(m[0][0]), cy: y(m[0][1]), r: 4 }));
      }
      for (const t of ticks) svg.append(s("text", { class: "grad", x: x(t), y: y0 + hp + 15, "text-anchor": "middle" }, String(t / 12)));
    });

    // crosshair: one month, every source
    const reticule = s("line", { class: "reticule", y1: haut, y2: bas, visibility: "hidden" });
    const marques = panneaux.map(() => s("circle", { class: "point", r: 4.5, visibility: "hidden" }));
    svg.append(reticule, ...marques);
    const index = Object.fromEntries(panneaux.map((p) => [p, new Map(th.chrono[p].map((d) => [numMois(d[0]), d]))]));
    svg.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect();
      const px = ((e.clientX - r.left) / r.width) * W;
      const evVise = e.target.closest?.(".ev");
      if (evVise) {
        const ev = th.evenements[+evVise.dataset.ev - 1];
        return montrer(e, [ev.nom, dateLongue(ev.debut)]);
      }
      const m = Math.max(m0, Math.min(m1, Math.round(m0 + ((px - g) / larg) * (m1 - m0))));
      reticule.setAttribute("x1", x(m)); reticule.setAttribute("x2", x(m));
      reticule.setAttribute("visibility", "visible");
      const lignes = [moisLong(isoMois(m))];
      panneaux.forEach((p, i) => {
        const d = index[p].get(m);
        marques[i].setAttribute("visibility", d ? "visible" : "hidden");
        if (d) {
          marques[i].setAttribute("cx", x(m)); marques[i].setAttribute("cy", ys[p](d[1] / d[2]));
        }
        const nom = ix.sources[p].split(",")[0].split(" (")[0];
        lignes.push(d ? `${nom} : ${pct(d[1] / d[2])} (${nombre(d[1])} sur ${nombre(d[2])})` : `${nom} : pas de données`);
        if (d && d.length > 3) lignes.push(`  ${pluriel(d[3], "membre")} de l'exécutif en parle${d[3] > 1 ? "nt" : ""}, sur ${nombre(Math.round(d[4]))} en fonction (moyenne du mois)`);
      });
      montrer(e, lignes);
    });
    svg.addEventListener("pointerleave", () => {
      cacher();
      for (const el of [reticule, ...marques]) el.setAttribute("visibility", "hidden");
    });
    boite.replaceChildren(svg);

    $("evenements").replaceChildren(...th.evenements.map((e, i) => {
      const li = h("li", {}, h("span", { class: "num" }, String(i + 1)),
        h("span", {}, h("time", { datetime: e.debut }, dateLongue(e.debut)), " ", e.nom, " ",
          h("span", { class: "ref" }, "(", lien(e.url, "source"), ", ", e.statut, ")")));
      const viser = (oui) => svg.querySelector(`[data-ev="${i + 1}"]`)?.classList.toggle("vise", oui);
      li.addEventListener("pointerenter", () => viser(true));
      li.addEventListener("pointerleave", () => viser(false));
      return li;
    }));
  }

  // ---------- 2. comparison tables ----------
  // steps of the strips, common to every row of a table
  function pasDeTemps(vue) {
    const v = VUES[vue];
    const pas = new Set();
    for (const [k, a] of Object.entries(th.acteurs)) {
      if (k.startsWith(`${v.type}|`) && k.endsWith(`|${v.per()}`)) for (const t of a.temps || []) pas.add(t[0]);
    }
    const dates = [...pas].sort();
    if (!dates.length) return [];
    if (vue === "medias") return dates;
    // months and quarters without any sitting stay visible as gaps
    const saut = vue === "groupes" ? 1 : 3;
    const out = [];
    for (let m = numMois(dates[0]); m <= numMois(dates.at(-1)); m += saut) out.push(isoMois(m));
    return out;
  }
  const nomPas = (vue, iso) => (vue === "medias"
    ? (th.pas_presse === "jour" ? dateLongue(iso) : `semaine du ${dateLongue(iso)}`)
    : vue === "groupes" ? moisLong(iso) : trimestre(iso));

  function classes(vue, ids) {
    if (vue === "medias") {
      return { classe: (t) => (t[1] === 0 ? 0 : t[1] === 1 ? 1 : t[1] < 4 ? 2 : t[1] < 8 ? 3 : 4),
        noms: ["aucun article", "1", "2 ou 3", "4 à 7", "8 et plus"], absent: "aucun article collecté" };
    }
    const min = MIN_PAS[VUES[vue].type];
    const parts = ids.flatMap((i) => (acteur(vue, i)?.temps || []).filter((t) => t[2] >= min).map((t) => t[1] / t[2]));
    const max = Math.max(...parts, 0.001);
    const b = [[0.1, 0.2, 0.4], [0.05, 0.1, 0.2], [0.02, 0.05, 0.1], [0.01, 0.02, 0.05], [0.005, 0.01, 0.02]]
      .find((t) => t[2] <= 0.7 * max) || [0.002, 0.005, 0.01];
    return { classe: (t) => (t[2] < min ? null : t[1] === 0 ? 0 : 1 + b.filter((x) => t[1] / t[2] >= x).length),
      noms: ["0 %", `moins de ${pctRond(b[0])}`, `${pctRond(b[0])} à ${pctRond(b[1])}`, `${pctRond(b[1])} à ${pctRond(b[2])}`, `${pctRond(b[2])} et plus`],
      absent: `moins de ${min} passages` };
  }

  function dessinerTable(vue) {
    const v = VUES[vue];
    const boite = $(`table-${vue}`);
    const ids = vue === "medias" ? Object.keys(ix.medias) : vue === "groupes" ? ix.familles : lignesPersonnes();
    const sel = choisis(vue);
    const dates = pasDeTemps(vue);
    const kl = classes(vue, ids);
    const large = boite.clientWidth - 40 - 240 - 70 - L_POINT - 40 - (vue === "personnes" ? 90 : 0);
    const pas = Math.max(6, Math.min(23, Math.floor((innerWidth > 720 ? large : boite.clientWidth - 60) / Math.max(1, dates.length))));
    const lBande = pas * dates.length;

    const avec = ids.map((i) => acteur(vue, i)).filter(Boolean);
    const solides = avec.filter((a) => a.ok);
    const max = echelle(Math.max(...(solides.length ? solides : avec).map((a) => a.haut), 0.001));
    const px = (p) => 6 + Math.min(1, p / max) * (L_POINT - 12);
    const somme = avec.reduce((t, a) => [t[0] + a.n, t[1] + a.total], [0, 0]);
    const ref = vue !== "personnes" && somme[1] ? somme[0] / somme[1] : null;

    const point = (a) => {
      const svg = s("svg", { width: L_POINT, height: 22, viewBox: `0 0 ${L_POINT} 22` });
      svg.append(s("line", { class: "grille", x1: 6, x2: L_POINT - 6, y1: 11, y2: 11 }));
      if (ref !== null) svg.append(s("line", { class: "reference", x1: px(ref), x2: px(ref), y1: -3, y2: 25 }));
      svg.append(s("line", { class: "ic", x1: px(a.bas), x2: px(a.haut), y1: 11, y2: 11 }),
        s("circle", { class: "rond", cx: px(a.part), cy: 11, r: 5.5 }));
      return svg;
    };
    const bande = (id, a) => {
      const svg = s("svg", { width: lBande, height: 18, viewBox: `0 0 ${lBande} 18` });
      const par = new Map((a?.temps || []).map((t) => [t[0], t]));
      dates.forEach((d, i) => {
        const t = par.get(d);
        const k = t ? kl.classe(t) : null;
        const cell = k === null ? s("circle", { class: "kx", cx: i * pas + pas / 2 - 1, cy: 9, r: 1.5 })
          : s("rect", { class: `k${k}`, x: i * pas, y: 1, width: pas - 2, height: 16, rx: 2 });
        const zone = s("rect", { x: i * pas, y: 0, width: pas, height: 18, fill: "transparent" });
        survol(zone, () => [t ? (vue === "medias" ? pluriel(t[1], "article") : `${pct(t[1] / t[2])} des passages`) : "pas de données",
          t ? `${nombre(t[1])} sur ${nombre(t[2])} ${v.unite}s${vue === "medias" ? " collectés" : ""}` : null,
          `${v.nom(id)}, ${nomPas(vue, d)}`].filter(Boolean));
        svg.append(cell, zone);
      });
      return svg;
    };

    const enteteBande = () => {
      const partiel = vue === "medias" && th.pas_presse === "jour" ? joursPartiels() : new Set();
      const haut = partiel.size ? 34 : 16;
      const svg = s("svg", { width: lBande, height: haut, viewBox: `0 0 ${lBande} ${haut}` });
      dates.forEach((d, i) => {
        const marque = vue === "medias" ? (th.pas_presse === "jour" ? i % 7 === 0 : i % 4 === 0) : d.slice(5, 7) === "01";
        if (marque && i * pas < lBande - 24) {
          svg.append(s("text", { class: "grad", x: i * pas, y: 12 }, vue === "medias" ? dateCourte(d) : d.slice(0, 4)));
        }
        if (partiel.has(d)) svg.append(s("rect", { class: "kx", x: i * pas, y: 30, width: pas - 2, height: 3 }));
      });
      if (partiel.size) {
        const i = dates.findIndex((d) => partiel.has(d));
        svg.append(s("text", { class: "grad", x: Math.min(i * pas, lBande - 100), y: 26 }, "collecte partielle"));
      }
      return svg;
    };
    const entetePoint = () => {
      const svg = s("svg", { width: L_POINT, height: 34, viewBox: `0 0 ${L_POINT} 34` });
      svg.append(s("text", { class: "grad", x: 6, y: 30 }, "0 %"),
        s("text", { class: "grad", x: L_POINT - 6, y: 30, "text-anchor": "end" }, pctRond(max)));
      if (ref !== null) {
        const t = `ensemble ${pct(ref)}`;
        const ancre = px(ref) < 60 ? "start" : px(ref) > L_POINT - 60 ? "end" : "middle";
        svg.append(s("text", { class: "grad", x: ancre === "start" ? Math.max(0, px(ref) - 14) : px(ref), y: 12, "text-anchor": ancre }, t));
      }
      return svg;
    };

    const ligne = (id) => {
      const a = acteur(vue, id);
      const on = sel.includes(id);
      const sous = vue === "personnes" ? h("small", {}, etiquette(id)) : null;
      const image = vue === "personnes" ? vignette("personne", id, nomPersonne(id)) : vue === "groupes" ? vignette("parti", id, id) : null;
      const choix = h("button", { class: "choix", type: "button", "aria-pressed": String(on), "data-id": id,
        onclick: () => basculer(vue, id) }, image, h("span", {}, v.nom(id), sous));
      if (vue === "personnes") survolPersonne(choix, id);
      if (vue === "groupes") survolGroupe(choix, id);
      const tr = h("tr", { class: [on && "choisi", a && !a.ok && "faible"].filter(Boolean).join(" ") || null },
        h("td", {}, choix),
        h("td", { class: "nb" }, a ? pct(a.part) : ""),
        h("td", { class: "dessin" }, a ? point(a) : h("span", { class: "ref" }, vue === "personnes" ? "aucun passage en séance" : "")),
        vue === "personnes" ? h("td", { class: "nb presse" }, th.presse[id] ? nombre(th.presse[id].n) : "") : null,
        h("td", { class: "dessin" }, a && a.temps ? bande(id, a) : ""));
      if (a) {
        survol(tr.children[2], () => [`${pct(a.part)} des ${v.unite}s`, `${nombre(a.n)} sur ${nombre(a.total)}, ${v.nom(id)}`,
          `marge d'erreur : de ${pct(a.bas)} à ${pct(a.haut)}${a.ok ? "" : " (peu de données)"}`]);
      }
      return tr;
    };

    const corps = h("tbody", {});
    if (vue === "medias") {
      for (const r of ix.rubriques) {
        const deR = ids.filter((i) => ix.medias[i].rubrique === r).sort((a, b) => nomMedia(a).localeCompare(nomMedia(b), "fr"));
        if (deR.length) corps.append(h("tr", { class: "rubrique" }, h("th", { colspan: 4, scope: "colgroup" }, r)), ...deR.map(ligne));
      }
    } else corps.append(...ids.filter((i) => vue === "personnes" || acteur(vue, i)).map(ligne));

    const titreBande = vue === "medias" ? `Articles sur le thème, par ${th.pas_presse}`
      : vue === "groupes" ? "Part des passages, par mois" : "Part des passages, par trimestre";
    const table = h("table", { class: "comparer" }, h("thead", {}, h("tr", {},
      h("th", { scope: "col" }, ""),
      h("th", { scope: "col", class: "nb" }, "Part"),
      h("th", { scope: "col" }, vue === "medias" ? "Part des articles du média" : "Part des passages en séance", entetePoint()),
      vue === "personnes" ? h("th", { scope: "col", class: "nb" }, "Articles de presse") : null,
      h("th", { scope: "col" }, titreBande, enteteBande()))), corps);
    const legende = h("div", { class: "legende" },
      ...kl.noms.map((n, i) => h("span", {}, h("i", { style: `background:var(--c${i})` }), n)),
      h("span", {}, h("i", { class: "manque" }), kl.absent));
    boite.replaceChildren(table, legende);
  }

  // days when far fewer articles than usual were collected (no run for a while: feeds only keep their last items)
  function joursPartiels() {
    const n = ix.presse.jours.map((j) => j[1]).sort((a, b) => a - b);
    const mediane = n[Math.floor(n.length / 2)];
    return new Set(ix.presse.jours.filter((j) => j[1] < 0.5 * mediane).map((j) => j[0]));
  }

  // ---------- 3. face to face ----------
  const bloc = (titre, contenu) => [h("h5", {}, titre), contenu];
  const rien = (t) => h("p", { class: "rien" }, t);

  function blocMots(a, unite) {
    const min = ix.seuils[`min_${unite}s_vocabulaire`];
    if (!a || a.n < min) return rien(`Trop peu ${unite === "article" ? "d'articles" : "de passages"} (${a ? a.n : 0}) pour dégager un vocabulaire : il en faut ${min}.`);
    if (!a.mots?.length) return rien("Aucun mot ne se détache nettement des autres.");
    return h("ul", { class: "mots" }, a.mots.map(([t, n]) => h("li", { title: `dans ${pluriel(n, unite)} sur ${nombre(a.n)}` }, t, h("small", {}, nombre(n)))));
  }
  const blocPassages = (a, id) => (a?.passages?.length
    ? h("ul", { class: "titres" }, a.passages.map((p) => h("li", {}, "« ", p.texte[0], h("mark", {}, p.texte[1]), p.texte[2], " »",
      h("small", {}, p.qui === id ? null : [personne(p.qui), ", "], lien(p.url, `séance du ${dateLongue(p.jour)}`)))))
    : rien("Aucun passage assez long à citer."));
  const enLigne = (paires, nom) => h("p", { class: "cites" }, paires.flatMap(([i, n], k) => [k ? ", " : "", nom(i), h("small", {}, nombre(n))]));
  const listeArticles = (arts) => h("ul", { class: "titres" }, arts.map((x) => h("li", {}, lien(x.url, x.titre), h("small", {}, x.note))));

  function fiche(vue, id) {
    const a = acteur(vue, id);
    const v = VUES[vue];
    const corps = [];
    // name and figures, beside the portrait or the logo
    const tete = (image, ...sous) => corps.push(h("header", { class: "fiche-tete" }, image,
      h("div", {}, h("h4", {}, v.nom(id)), sous.map((t) => h("p", { class: "sous" }, t)))));
    const compte = a ? `${pluriel(a.n, v.unite)} sur ${nombre(a.total)} (${pct(a.part)})` : null;
    if (vue === "medias") {
      tete(null, ix.medias[id].type, compte || "aucun article collecté");
      corps.push(...bloc("Mots qui le distinguent", blocMots(a, "article")));
      corps.push(...bloc("Personnalités nommées", a?.cites ? enLigne(a.cites, personne) : rien("Aucune dans les articles sur ce thème.")));
      corps.push(...bloc("Derniers titres", a?.articles
        ? listeArticles(a.articles.map(([titre, url, d]) => ({ titre, url, note: dateLongue(d) }))) : rien("Aucun article sur ce thème.")));
    } else if (vue === "groupes") {
      tete(survolGroupe(vignette("parti", id, id, "moyenne"), id), compte || "aucun passage");
      corps.push(...bloc("Mots qui le distinguent", blocMots(a, "passage")));
      corps.push(...bloc("Qui en parle le plus", a?.orateurs ? enLigne(a.orateurs, personne) : rien("Personne.")));
      corps.push(...bloc("Derniers passages en séance", blocPassages(a, id)));
    } else {
      const fonction = ix.personnes[id][2];
      const p = th.presse[id];
      tete(survolPersonne(vignette("personne", id, nomPersonne(id), "moyenne"), id), [etiquette(id), fonction].filter(Boolean).join(", "),
        compte ? `En séance : ${compte}` : "Aucun passage en séance sur ce thème");
      corps.push(...bloc("Mots qui distinguent ses interventions", blocMots(a, "passage")));
      corps.push(...bloc("Derniers passages en séance", blocPassages(a, id)));
      corps.push(...bloc("Son nom dans la presse, sur ce thème", p
        ? h("div", {}, enLigne(p.medias, nomMedia),
          listeArticles(p.articles.slice(0, 4).map(([m, titre, url, d]) => ({ titre, url, note: `${nomMedia(m)}, ${dateLongue(d)}` }))))
        : rien("Aucun article collecté sur ce thème ne cite son nom.")));
    }
    return h("article", { class: "fiche" }, corps);
  }

  function dessinerVue(vue) {
    dessinerTable(vue);
    const sel = choisis(vue);
    $(`face-${vue}`).replaceChildren(...(sel.length ? sel.map((id) => fiche(vue, id))
      : [rien("Cocher des lignes du tableau pour les comparer ici.")]));
    const regle = { medias: "les quatre médias qui ont le plus d'articles sur le thème",
      groupes: "les quatre groupes qui ont le plus de passages sur le thème",
      personnes: "pour chacun des quatre groupes ci-dessus, la personne la plus nommée par la presse sur ce thème, sinon celle qui en parle le plus en séance" }[vue];
    $(`aide-${vue}`).textContent = `Cocher jusqu'à ${MAX_FACE} lignes du tableau.${etat[vue] ? "" : ` Par défaut : ${regle}.`}`;
    // open data tables follow the selection
    for (const d of document.querySelectorAll(`[data-tableau="${vue}"]`)) if (d.open) remplirTableau(d);
  }

  // ---------- data tables (opened on demand) ----------
  function remplirTableau(d) {
    const vue = d.dataset.tableau;
    const lignes = vue === "chrono"
      ? PANNEAUX.flatMap((p) => th.chrono[p].map((t) => [ix.sources[p], moisLong(t[0]), t[1], t[2]]))
        .concat(th.chrono.dila.filter((t) => t.length > 3)
          .map((t) => ["Exécutif, membres qui en parlent (sur l'effectif moyen en fonction)", moisLong(t[0]), t[3], t[4]]))
      : (vue === "personnes" ? lignesPersonnes() : vue === "groupes" ? ix.familles : Object.keys(ix.medias))
        .flatMap((i) => (acteur(vue, i)?.temps || []).map((t) => [VUES[vue].nom(i), nomPas(vue, t[0]), t[1], t[2]]));
    d.querySelector("div").replaceChildren(h("table", { class: "brut" },
      h("thead", {}, h("tr", {}, ["Source", "Période", "Sur le thème", "Total", "Part"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, lignes.map((l) => h("tr", {}, h("td", {}, l[0]), h("td", {}, l[1]), h("td", {}, nombre(l[2])),
        h("td", {}, nombre(l[3])), h("td", {}, l[3] ? pct(l[2] / l[3]) : ""))))));
  }

  // ---------- page ----------
  function dessiner() {
    document.title = `${th.nom} : Paroles & Actes`;
    $("titre").textContent = th.nom;
    const seance = th.chrono.an_seance;
    const pic = seance.reduce((m, d) => (d[2] && d[1] / d[2] > (m ? m[1] / m[2] : 0) ? d : m), null);
    $("resume").textContent = (pic ? `À l'Assemblée, le thème culmine en ${moisLong(pic[0])} : ${pct(pic[1] / pic[2], 0)} des passages en séance. ` : "")
      + `Dans la presse collectée depuis le ${dateLongue(ix.presse.debut)}, ${pluriel(th.n_presse, "article")} en ${th.n_presse > 1 ? "parlent" : "parle"}.`;
    const { debut, fin } = ix.presse;
    $("lede-medias").textContent = `Part des articles de chaque média qui mentionnent le thème dans le titre ou le début du résumé, du ${dateLongue(debut)} au ${dateLongue(fin)}. La collecte est récente : les écarts sont encore fragiles.`;
    const leg = etat.leg === "leg17" ? "17e législature" : "16e législature";
    $("lede-groupes").textContent = `Part des passages en séance qui mentionnent le thème, ${leg}. Un passage est un paragraphe du compte rendu ; la présidence et les interruptions sont exclues.`;
    $("lede-personnes").textContent = `Ce que chaque personne en dit en séance (${leg}) et les articles de presse où son nom apparaît sur ce thème. Être nommé ne dit rien du ton de l'article.`;
    dessinerChrono();
    for (const vue of ["medias", "groupes", "personnes"]) dessinerVue(vue);
    for (const d of document.querySelectorAll('[data-tableau="chrono"]')) if (d.open) remplirTableau(d);

    const ids = [...new Set([...Object.keys(th.presse), ...Object.keys(th.acteurs)
      .filter((k) => k.startsWith("personne|") && k.endsWith(etat.leg)).map((k) => k.split("|")[1])])];
    $("noms").replaceChildren(...ids.map((i) => [nomPersonne(i), etiquette(i)]).sort((a, b) => a[0].localeCompare(b[0], "fr"))
      .map(([n, f]) => h("option", { value: n }, f)));
    $("recherche-info").textContent = "";
    $("motif-note").textContent = [th.commentaire, "Expression régulière appliquée au texte en minuscules et sans accents."].filter(Boolean).join(". ");
    $("motif").textContent = th.motif + (th.exclusion ? `\n\nsauf : ${th.exclusion}` : "");
  }

  function charger(id) {
    etat.theme = id;
    $("choix-theme").value = id;
    ecrireAdresse();
    if (cache[id]) { th = cache[id]; return dessiner(); }
    $("page").classList.add("attente");
    const sc = h("script", { src: `donnees/${encodeURIComponent(id)}.js` });
    sc.onerror = () => {
      $("page").classList.remove("attente");
      $("resume").textContent = "Les données de ce thème sont introuvables. Relancer « make site ».";
    };
    document.head.append(sc);
  }

  window.PA = {
    images: Bulle.charger,
    index(d) {
      ix = d;
      $("choix-theme").replaceChildren(...ix.themes.map((t) => h("option", { value: t.id }, t.nom)));
      for (const el of document.querySelectorAll("[data-seuil]")) el.textContent = ix.seuils[el.dataset.seuil];
      $("pied").textContent = `Page générée le ${dateLongue(ix.genere)}. Sources : Assemblée nationale (open data, Licence Ouverte), DILA (discours publics de vie-publique.fr, Licence Ouverte 2.0), API YouTube, flux RSS des médias (titres et liens). Méthode : docs/methodologie/comparaison_acteurs.md.`;
      lireAdresse();
      $("choix-leg").value = etat.leg;
      charger(etat.theme || (ix.themes.some((t) => t.id === "immigration") ? "immigration" : ix.themes[0].id));
    },
    theme(d) {
      cache[d.id] = d;
      if (d.id !== etat.theme) return; // an older request arriving late
      th = d;
      $("page").classList.remove("attente");
      dessiner();
    },
  };

  $("choix-theme").addEventListener("change", (e) => charger(e.target.value));
  $("choix-leg").addEventListener("change", (e) => { etat.leg = e.target.value; ecrireAdresse(); dessiner(); });
  // section links scroll without replacing the state kept in the address
  document.querySelector("nav.sections").addEventListener("click", (e) => {
    const cible = e.target.closest("a")?.getAttribute("href");
    if (!cible) return;
    e.preventDefault();
    document.querySelector(cible).scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  });
  addEventListener("hashchange", () => { if (lireAdresse()) { $("choix-leg").value = etat.leg; charger(etat.theme); } });
  $("recherche").addEventListener("submit", (e) => {
    e.preventDefault();
    const sansAccent = (t) => t.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();
    const q = sansAccent($("nom").value);
    if (!q) return;
    const ids = Object.keys(ix.personnes).filter((i) => sansAccent(nomPersonne(i)).includes(q));
    const exact = ids.filter((i) => sansAccent(nomPersonne(i)) === q);
    const id = exact[0] || (ids.length === 1 ? ids[0] : null);
    const info = $("recherche-info");
    if (!id) {
      info.textContent = ids.length ? `${ids.length} noms correspondent : préciser le prénom.` : "Aucune personne de ce nom dans le corpus.";
      return;
    }
    $("nom").value = "";
    if (!etat.ajouts.includes(id)) etat.ajouts.push(id);
    if (!choisis("personnes").includes(id)) basculer("personnes", id);
    info.textContent = `${nomPersonne(id)} est dans le face à face.`;
  });
  for (const d of document.querySelectorAll("[data-tableau]")) d.addEventListener("toggle", () => { if (d.open && th) remplirTableau(d); });
  let attente = null;
  let largeur = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === largeur) return;
    largeur = innerWidth;
    clearTimeout(attente);
    attente = setTimeout(() => th && dessiner(), 150);
  });
})();
