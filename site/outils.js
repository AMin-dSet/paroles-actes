// Small functions shared by the pages: building elements, numbers and dates in French, and
// the way a vote is written and drawn everywhere (for, against, abstention).
// All texts go through text nodes (titles and quotes are third-party data).
"use strict";

const Outils = (() => {
  // ---------- elements ----------
  const SVG = "http://www.w3.org/2000/svg";
  function h(tag, attrs, ...enfants) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    el.append(...enfants.flat(Infinity).filter((x) => x !== null && x !== undefined && x !== false));
    return el;
  }
  function s(tag, attrs, ...enfants) {
    const el = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
    el.append(...enfants.flat());
    return el;
  }
  const hote = (url) => { try { return new URL(url).protocol.startsWith("http") ? url : null; } catch { return null; } };
  const lien = (url, texte) => (hote(url) ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, texte) : texte);
  const defilement = () => (matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth");

  // ---------- numbers, dates, words ----------
  const nf = new Intl.NumberFormat("fr-FR");
  const nombre = (n) => nf.format(n);
  const pct = (p) => new Intl.NumberFormat("fr-FR", { style: "percent", maximumFractionDigits: 0 }).format(p);
  const premier = (texte) => texte.replace(/^1 /, "1er ");
  const jour = (iso) => new Date(iso + "T12:00:00");
  const dateLongue = (iso) => premier(jour(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" }));
  const dateCourte = (iso) => premier(jour(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short" }));
  const moisLong = (iso) => jour(iso).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
  const majuscule = (t) => t.charAt(0).toUpperCase() + t.slice(1);
  const pluriel = (n, mot, fin = "s") => `${nombre(n)} ${mot}${n > 1 ? fin : ""}`;
  const sansAccent = (t) => t.normalize("NFD").replace(/\p{M}/gu, "").replace(/[’']/g, "'").toLowerCase().trim();

  // ---------- votes ----------
  const POSITIONS = { p: "Pour", c: "Contre", a: "Abstention", n: "Non-votant" };
  const etiquettePosition = (p) => h("span", { class: `position pos-${p || "x"}` }, p ? POSITIONS[p] : "Partagé");
  // One horizontal bar: for, abstentions, against, then the members who did not vote
  function barre(pour, abst, contre, total, titre) {
    const reste = Math.max(0, total - pour - abst - contre);
    const parts = [["p", pour], ["a", abst], ["c", contre], ["v", reste]].filter(([, n]) => n > 0);
    return h("div", { class: "barre-vote", role: "img", "aria-label": titre },
      parts.map(([k, n]) => h("i", { class: `b-${k}`, style: `flex-grow:${n}` })));
  }
  const phraseVotes = (p, c, a) => [`${nombre(p)} pour`, `${nombre(c)} contre`, pluriel(a, "abstention")].map((t) => t.replace(" ", "\u00a0")).join(", ");
  const legende = (absents) => h("p", { class: "legende" },
    [["b-p", "pour"], ["b-a", "abstention"], ["b-c", "contre"], absents ? ["b-v", "n'ont pas voté"] : null]
      .filter(Boolean).map(([k, t]) => h("span", {}, h("i", { class: k }), t)));

  return {
    h, s, hote, lien, defilement, nombre, pct, premier, jour, dateLongue, dateCourte, moisLong, majuscule, pluriel,
    sansAccent, POSITIONS, etiquettePosition, barre, phraseVotes, legende,
  };
})();
