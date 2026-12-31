// One page about one actor of the Assemblée, for a theme and a period: what they said, voted
// and tabled. Shared by the tabs "Élus" (a deputy) and "Partis" (the group of a party), which
// give their words, their rows and what is proper to them (elus.js, partis.js). Votes, texts,
// events and deputies come from donnees/elus/*.js, written by analysis/construire_elus.py.
// This script filters, counts and draws: it never judges.
// All texts go through text nodes (titles and quotes are third-party data).
"use strict";

const Fiche = (P) => {
  const PAR_PAGE = 15; // rows shown at once in each list
  const MAX_TITRES = 4; // texts named in a summary
  const MIN_PAROLES = 50; // speeches needed to compare the share of a theme
  const {
    h, s, lien, defilement, nombre, pct, dateLongue, moisLong, majuscule, pluriel, sansAccent, POSITIONS,
    etiquettePosition, barre, phraseVotes, legende,
  } = Outils; // outils.js
  const { cacher, survol, vignette } = Bulle; // bulle.js

  const $ = (id) => document.getElementById(id);
  const cache = {};
  let ix = null; // list of the deputies, themes, groups
  let co = null; // votes, texts and events, shared by all
  let montre = null; // the deputy or the party shown
  let etat = { id: null, theme: "", periode: "", mois: null, volet: null };

  const TYPES_TEXTES = {
    loi: "Proposition de loi", loi_constitutionnelle: "Proposition de loi constitutionnelle",
    loi_organique: "Proposition de loi organique", loi_referendaire: "Proposition de loi référendaire",
    resolution: "Proposition de résolution", resolution_europeenne: "Proposition de résolution européenne",
    commission_enquete: "Demande de commission d'enquête", destitution: "Proposition de destitution du Président",
  };
  const STATUTS = {
    loi: "devenue loi", adoptee: "adoptée par l'Assemblée", rejetee: "rejetée", retiree: "retirée",
    seance: "débattue en séance, sans vote final", commission: "examinée en commission", deposee: "déposée, pas examinée",
  };
  const SECTIONS = { paroles: "Ses prises de position", votes: "Ses votes", propositions: "Ses propositions" };
  // the most explicit wordings, tried first when one sentence must stand for a theme
  const RANG_FORMULES = { soutien: 0, opposition: 0, vote: 0, demande: 1, exigence: 2 };

  // ---------- reading the rows ----------
  const personne = ([id, prenom, nom, groupe, departement, num, circo, enFonction, leg]) => (
    { id, prenom, nom, nomComplet: `${prenom} ${nom}`, groupe, departement, num, circo, enFonction, leg });
  const texteVote = ([numero, leg, date, type, objet, lecture, adopte, pour, contre, abst, loi, texte, themes]) => (
    { numero, leg, date, type, objet, lecture, adopte, pour, contre, abst, loi, texte, themes });
  const proposition = ([type, titre, date, statut, signataires, url, loi, themes]) => (
    { type, titre: majuscule(titre), date, statut, signataires, url, loi, themes });
  const evenement = ([nom, debut, fin, themes, url, scrutin]) => ({ nom, debut, fin, themes, url, scrutin });

  const urlScrutin = (v) => `https://www.assemblee-nationale.fr/dyn/${v.leg}/scrutins/${v.numero}`;
  function urlSeance(doc) {
    const uid = doc.split("#")[0];
    return `https://www.assemblee-nationale.fr/dyn/${uid.match(/L(\d+)S/)?.[1]}/comptes-rendus/seance/${uid}`;
  }
  const rangMois = (iso) => (+iso.slice(0, 4) - +ix.mois0.slice(0, 4)) * 12 + +iso.slice(5, 7) - +ix.mois0.slice(5, 7);
  function isoMois(m) {
    const n = +ix.mois0.slice(0, 4) * 12 + +ix.mois0.slice(5, 7) - 1 + m;
    return `${Math.floor(n / 12)}-${String((n % 12) + 1).padStart(2, "0")}-01`;
  }
  const moisCourt = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("fr-FR", { month: "short", year: "numeric" });
  const rangTheme = () => ix.themes.findIndex((t) => t[0] === etat.theme);
  const rangGroupe = (g) => ix.groupes[g]?.[1] ?? 999;
  const nomGroupe = (g) => (g === "NI" ? "Non-inscrits" : ix.groupes[g]?.[0] || g);
  const ordinal = (n) => (n === 1 ? "1re" : `${n}e`);
  const circonscription = (p) => (p.departement ? `${p.departement}, ${ordinal(p.circo)} circonscription` : "");
  const adresse = (id, theme = "", periode = "") => {
    const p = new URLSearchParams({ [P.cle]: id });
    if (theme) p.set("theme", theme);
    if (periode) p.set("periode", periode);
    return `#${p}`;
  };

  // ---------- what is shown: one theme (or all), one period ----------
  function bornes() {
    const debut = ix.legislatures[16][0];
    if (etat.periode === "17") return [ix.legislatures[17][0], ix.genere];
    if (etat.periode === "16") return [debut, ix.legislatures[16][1]];
    if (etat.periode === "12m") return [isoMois(rangMois(ix.genere) - 11), ix.genere];
    return [debut, ix.genere];
  }

  // the rows of the file, with the votes and the texts they designate; read once
  const lus = new WeakMap();
  function lire(d) {
    if (!lus.has(d)) lus.set(d, {
      votes: co.scrutins.map((v, i) => ({ ...v, ...P.vote(d, i), rang: i })).filter((v) => v.p !== "."),
      signatures: d.signatures.map((x) => ({ ...co.textes[x[0]], ...P.signature(x) })),
      phrases: d.phrases.map(P.phrase),
      extraits: (d.extraits || []).map(([t, date, doc, cite]) => ({ themes: [t], date, doc, cite })),
      passages: d.passages.map(P.passage),
    });
    return lus.get(d);
  }
  function choisir(d, theme = rangTheme()) {
    const [debut, fin] = bornes();
    const [m0, m1] = [rangMois(debut), rangMois(fin)];
    const garde = (x) => x.date >= debut && x.date <= fin && (theme < 0 || x.themes.includes(theme));
    const { votes, signatures, phrases, extraits, passages } = lire(d);
    const gardes = votes.filter(garde);
    return {
      theme, debut, fin, m0, m1, signatures: signatures.filter(garde), phrases: phrases.filter(garde), extraits: extraits.filter(garde),
      passages: passages.filter((x) => x.theme === theme && x.mois >= m0 && x.mois <= m1),
      censures: gardes.filter((v) => v.type === "motion_censure"),
      votes: gardes.filter((v) => v.type !== "motion_censure"),
    };
  }

  const somme = (liste, f) => liste.reduce((a, x) => a + f(x), 0);
  const compter = (votes) => ({
    p: votes.filter((v) => v.p === "p").length, c: votes.filter((v) => v.p === "c").length,
    a: votes.filter((v) => v.p === "a").length,
  });
  // one vote per text: the last one they took part in, else the last one
  function derniersVotes(votes) {
    const textes = new Map();
    for (const v of votes) {
      const deja = textes.get(v.texte);
      if (!deja || "pcax".includes(v.p) || !"pcax".includes(deja.p)) textes.set(v.texte, v);
    }
    return [...textes.values()];
  }
  // Share of a theme in their speeches, and in those of all deputies the same
  // months. Speeches made as a minister are left out of both.
  function parts(d, sel) {
    if (sel.theme < 0) return null;
    const mois = new Map();
    for (const x of lire(d).passages) if (x.theme === -1 && !x.gouv && x.mois >= sel.m0 && x.mois <= sel.m1) mois.set(x.mois, (mois.get(x.mois) || 0) + x.n);
    const total = somme([...mois.values()], (n) => n);
    if (total < MIN_PAROLES) return null;
    const tous = (t) => somme([...mois.keys()], (m) => co.ensemble[t]?.[m] || 0);
    return { part: somme(sel.passages.filter((x) => !x.gouv), (x) => x.n) / total, ensemble: tous(sel.theme) / Math.max(1, tous(-1)) };
  }
  // votes dated by an event of the chronology first, then those with the most voters
  const notoriete = (v) => (co.scrutinsEvenements.has(v.rang) ? 1e4 : 0) + v.pour + v.contre + v.abst;
  // a sentence said for the whole group first, then the most explicit, then the latest
  const rangPhrase = (x) => (x.auNom ? 0 : 10) + RANG_FORMULES[x.type];
  function phraseCle(phrases) {
    const bonnes = phrases.filter((x) => !x.gouv && x.texte.length <= 320);
    return [...(bonnes.length ? bonnes : phrases)]
      .sort((a, b) => rangPhrase(a) - rangPhrase(b) || b.date.localeCompare(a.date))[0];
  }

  // "226 prises de parole en séance, dont 213 au nom du Gouvernement"
  function phrasePassages(sel) {
    const [n, gouv] = [somme(sel.passages, (x) => x.n), somme(sel.passages.filter((x) => x.gouv), (x) => x.n)];
    if (!n) return "Aucune prise de parole en séance";
    return `${pluriel(n, "prise")} de parole en séance${P.parQui?.(sel) || ""}${!gouv ? "" : gouv === n ? ", au nom du Gouvernement" : `, dont ${nombre(gouv)} au nom du Gouvernement`}`;
  }
  const phraseParts = (r) => `${pct(r.part)} ${P.mots.sesParoles}, contre ${pct(r.ensemble)} pour l'ensemble des députés aux mêmes mois`;
  const auNom = (x) => (x.gouv ? ", au nom du Gouvernement" : x.auNom ? ", au nom du groupe" : "");
  const citation = (x) => h("blockquote", {}, `«\u00a0${sansGuillemets(x.texte)}\u00a0»`,
    h("small", {}, `${co.formules[x.type]}, ${dateLongue(x.date)}${auNom(x)}, `, P.parole?.(x), lien(urlSeance(x.doc), "compte rendu")));
  const sansGuillemets = (t) => t.replace(/^[«\s]+|[»\s]+$/g, "");

  // ---------- a deputy in a list ----------
  function carteElu(p, note = null, adresseElu = adresse(p.id)) {
    const lieu = p.departement ? `${p.departement} (${p.num}-${p.circo})` : "";
    const carte = h("a", { href: adresseElu, class: "elu" }, vignette("personne", p.id, p.nomComplet, "moyenne"),
      h("span", {}, h("b", {}, p.nomComplet), h("small", {}, lieu), p.enFonction ? null : h("small", {}, "mandat terminé"), note ? h("small", {}, note) : null));
    // the photo, larger; without a photo there is nothing to enlarge
    if (Bulle.fiche("personne", p.id)) survol(carte, [p.nomComplet, lieu], { type: "personne", id: p.id, nom: p.nomComplet, taille: "zoom" });
    return h("li", {}, carte);
  }
  const groupeIllustre = (g) => [Bulle.fiche("groupe", g) ? vignette("groupe", g, nomGroupe(g)) : null, nomGroupe(g)];
  // ---------- the fresco ----------
  function fonctionsDuMois(d, m) {
    const [a, b] = [isoMois(m), isoMois(m + 1)];
    return d.fonctions.filter((f) => f[0] !== "siege" && f[1] !== "NI" && f[3] < b && (f[4] === null || f[4] >= a))
      .map((f) => (f[0] === "groupe" ? `groupe ${f[1]}` : f[2]));
  }
  function comptesDuMois(sel, m) {
    const du = (x) => rangMois(x.date) === m;
    const votes = sel.votes.filter(du);
    return {
      votes, censures: sel.censures.filter(du), signatures: sel.signatures.filter(du), phrases: sel.phrases.filter(du),
      passages: somme(sel.passages.filter((x) => x.mois === m), (x) => x.n), ...compter(votes),
    };
  }

  function dessinerFresque(d, sel, boite) {
    const evs = co.evenements.filter((e) => e.debut >= sel.debut && e.debut <= sel.fin && (sel.theme < 0 || e.themes.includes(sel.theme)));
    const W = Math.max(300, boite.clientWidth - 40);
    const g = 54;
    const larg = W - g - 2;
    const n = sel.m1 - sel.m0 + 1;
    const pas = larg / n;
    const xm = (m) => g + (m - sel.m0) * pas;
    const xj = (iso) => Math.max(g, Math.min(g + larg, xm(rangMois(iso)) + ((+iso.slice(8, 10) - 1) / 31) * pas));
    const mois = Array.from({ length: n }, (_, i) => ({ m: sel.m0 + i, ...comptesDuMois(sel, sel.m0 + i) }));
    const fond = s("g", {});
    const dessin = s("g", {});
    // The title of a panel leads to the section of the page (vers, choix: the list opened there);
    // a click under it, on a month, leads to the same part of that month (volet)
    const titres = s("g", {});
    const panneaux = [];
    const titre = (texte, y, volet = null, vers = volet, choix = "") => {
      // the halo is apart: drawn letter by letter, it would cut the underline
      const el = [s("text", { class: "titre-panneau halo", x: g, y, "aria-hidden": "true" }, texte), s("text", { class: "titre-panneau", x: g, y }, texte)];
      panneaux.push({ haut: y - 16, volet });
      titres.append(volet ? survol(s("a", { href: `#${vers}`, "data-vers": vers, "data-choix": choix }, el), [`Aller à «\u00a0${SECTIONS[vers]}\u00a0»`]) : s("g", {}, el));
    };
    const grad = (texte, y) => dessin.append(s("text", { class: "grad", x: g - 7, y, "text-anchor": "end" }, texte));
    const ligne = (y) => dessin.append(s("line", { class: "base", x1: g, x2: g + larg, y1: y, y2: y }));
    const max = (f) => Math.max(0, ...mois.map(f));
    // a pile of bricks, one per item, from the line y0 up (sens -1) or down (sens 1)
    const largeur = Math.max(2, Math.min(18, pas - 2));
    const brique = (x, y0, i, u, sens, classe) => dessin.append(s("rect", {
      class: classe, x: x + (pas - largeur) / 2, y: sens < 0 ? y0 - (i + 1) * u : y0 + i * u + 1, width: largeur, height: Math.max(1.5, u - 1), rx: Math.min(1.5, u / 4),
    }));
    let y = 12;

    // who they were
    titre(P.mots.fonctions, y);
    y += 8;
    // two rows for a deputy: ministers stay deputies for a month, and members of a group
    const auGouvernement = d.fonctions.some((f) => f[0] === "gouvernement" && f[3] <= sel.fin && (!f[4] || f[4] >= sel.debut));
    for (const f of d.fonctions) {
      if (f[0] === "siege" || f[3] > sel.fin || (f[4] && f[4] < sel.debut)) continue;
      const [a, b] = [xj(f[3] < sel.debut ? sel.debut : f[3]), f[4] && f[4] < sel.fin ? xj(f[4]) : g + larg];
      if (f[1] === "NI" && b - a < 2 * pas) continue; // the days before the groups are formed
      const gouv = f[0] === "gouvernement";
      const nom = gouv ? "Gouvernement" : f[1];
      const bande = s("g", { class: gouv ? "bande gouv" : "bande" }, s("rect", { x: a, y: gouv ? y + 23 : y, width: Math.max(2, b - a - 1), height: 20, rx: 3 }));
      if (b - a > nom.length * 7.5 + 10) bande.append(s("text", { x: a + 7, y: (gouv ? y + 23 : y) + 14 }, nom));
      survol(bande, [f[2], `${dateLongue(f[3])} ${f[4] ? `au ${dateLongue(f[4])}` : ", en cours"}`.replace(" ,", ",")]);
      dessin.append(bande);
    }
    y += auGouvernement ? 43 : 20;

    // the debates: numbered for one theme, plain dots when there are too many
    const numeros = sel.theme >= 0;
    const [rayon, saut] = numeros ? [8, 19] : [4, 10];
    const haut = y + 26;
    const couloirs = [];
    const places = evs.map((e) => {
      let k = couloirs.findIndex((fin) => xj(e.debut) - fin >= saut);
      if (k < 0) { couloirs.push(0); k = couloirs.length - 1; }
      couloirs[k] = xj(e.debut);
      return k;
    });
    if (evs.length) titre("Événements et débats", y + 19);
    y = haut + (evs.length ? couloirs.length * saut + 6 : -20);

    // speeches
    const hp = 62;
    y += 20;
    titre(sel.theme < 0 ? "Prises de parole en séance" : "Prises de parole en séance sur ce thème", y, "paroles");
    y += 8 + hp;
    const mp = Math.max(4, max((x) => x.passages));
    for (const x of mois) {
      const explicites = new Set(x.phrases.map((f) => f.doc)).size;
      const haute = (k) => (k / mp) * hp;
      for (const [k, classe] of [[x.passages, "clair"], [explicites, "fonce"]]) {
        if (k) dessin.append(s("rect", { class: classe, x: xm(x.m) + (pas - largeur) / 2, y: y - haute(k), width: largeur, height: haute(k), rx: 1.5 }));
      }
    }
    ligne(y);
    grad(nombre(mp), y - hp + 5);
    grad("0", y + 4);

    // votes: for above the line, against below, abstentions apart
    const [vp, vc, va] = [max((x) => x.p), max((x) => x.c), max((x) => x.a)];
    y += 32;
    titre("Votes sur l'ensemble des textes", y, "votes");
    if (vp + vc + va) {
      const u = Math.max(3, Math.min(9, 110 / (vp + vc)));
      y += 8 + Math.max(vp * u, 12);
      grad("pour", y - Math.max(0, (vp * u) / 2 - 4));
      if (vc) grad("contre", y + Math.max(11, (vc * u) / 2 + 4));
      for (const x of mois) {
        for (const [k, sens] of [["p", -1], ["c", 1]]) {
          // the votes against the majority of the group at the end of the pile, outlined
          const pile = x.votes.filter((v) => v.p === k).sort((a, b) => a.ecart - b.ecart);
          pile.forEach((v, i) => brique(xm(x.m), y, i, u, sens, `v-${k}${v.ecart ? " ecart" : ""}`));
        }
      }
      ligne(y);
      y += Math.max(vc * u, 8);
      if (va) {
        const ua = Math.min(u, 6);
        y += 14 + va * ua;
        grad("abst.", y - Math.max(0, (va * ua) / 2 - 4));
        for (const x of mois) x.votes.filter((v) => v.p === "a").sort((a, b) => a.ecart - b.ecart)
          .forEach((v, i) => brique(xm(x.m), y, i, ua, -1, `v-a${v.ecart ? " ecart" : ""}`));
        ligne(y);
      }
    } else {
      y += 20;
      dessin.append(s("text", { class: "grad", x: g, y }, "Aucun vote dans cette sélection"));
    }

    // motions of censure: voted, or not
    if (sel.censures.length) {
      const mc = max((x) => x.censures.length);
      const u = Math.min(8, 48 / mc);
      y += 32;
      titre("Motions de censure", y, "censures", "votes", "Motions de censure");
      y += 8 + mc * u;
      for (const x of mois) [...x.censures].sort((a, b) => (b.p === "p") - (a.p === "p"))
        .forEach((v, i) => brique(xm(x.m), y, i, u, -1, v.p === "p" ? "fonce" : "creux"));
      ligne(y);
    }

    // texts signed
    y += 32;
    titre("Propositions de loi et de résolution", y, "propositions");
    const ms = max((x) => x.signatures.length);
    if (ms) {
      const hs = 54;
      const u = Math.min(9, hs / ms);
      y += 8 + ms * u;
      for (const x of mois) {
        const siennes = x.signatures.filter((t) => t.fort).length;
        const pile = (k0, k, classe) => k && dessin.append(s("rect", { class: classe, x: xm(x.m) + (pas - largeur) / 2, y: y - (k0 + k) * u, width: largeur, height: Math.max(1.5, k * u - (k0 ? 1 : 0)), rx: 1.5 }));
        pile(0, siennes, "fonce");
        pile(siennes, x.signatures.length - siennes, "clair");
      }
      ligne(y);
      grad(nombre(ms), y - ms * u + 5);
    } else {
      y += 20;
      dessin.append(s("text", { class: "grad", x: g, y }, "Aucune proposition dans cette sélection"));
    }

    // years, change of legislature
    const bas = y + 4;
    for (let m = sel.m0; m <= sel.m1; m++) {
      const iso = isoMois(m);
      if (iso.slice(5, 7) !== "01" && !(n <= 18 && (+iso.slice(5, 7) - 1) % 3 === 0)) continue;
      fond.append(s("line", { class: "grille", x1: xm(m), x2: xm(m), y1: haut - 20, y2: bas }));
      dessin.append(s("text", { class: "grad", x: xm(m) + 3, y: bas + 13 }, n <= 18 ? moisCourt(iso) : iso.slice(0, 4)));
    }
    const change = ix.legislatures[17][0];
    if (change > sel.debut && change < sel.fin) {
      fond.append(s("line", { class: "legislature", x1: xj(change), x2: xj(change), y1: 20, y2: bas }));
      dessin.append(s("text", { class: "grad", x: xj(change), y: 11, "text-anchor": "middle" }, "17e législature"));
    }
    const H = bas + 20;

    // one zone per month, under the events
    const zones = s("g", {}, mois.map((x) => {
      const zone = s("rect", { class: `zone${etat.mois === x.m ? " choisie" : ""}`, x: xm(x.m), y: haut - 20, width: pas, height: bas - haut + 20, "data-mois": x.m });
      survol(zone, () => [majuscule(moisLong(isoMois(x.m))), fonctionsDuMois(d, x.m).join(", ") || null,
        `${pluriel(x.passages, "prise")} de parole${x.phrases.length ? `, ${pluriel(new Set(x.phrases.map((f) => f.doc)).size, "position")} explicite${new Set(x.phrases.map((f) => f.doc)).size > 1 ? "s" : ""}` : ""}`,
        x.p + x.c + x.a ? `Votes : ${phraseVotes(x.p, x.c, x.a)}` : null,
        x.censures.length ? `Motions de censure : ${x.censures.filter((v) => v.p === "p").length} votées sur ${x.censures.length}` : null,
        x.signatures.length ? P.infoSignatures(x.signatures) : null,
        "Cliquer pour le détail"]);
      zone.addEventListener("click", (e) => {
        const r = svg.getBoundingClientRect();
        const yClic = ((e.clientY - r.top) * H) / r.height;
        ouvrirMois(d, sel, x.m, panneaux.filter((p) => p.haut <= yClic).at(-1)?.volet, true);
      });
      return zone;
    }));
    const marques = s("g", {}, evs.map((e, i) => {
      const [cx, cy] = [xj(e.debut), haut + rayon + places[i] * saut];
      const marque = s("g", { class: numeros ? "ev" : "ev petit", "data-ev": i },
        ...(numeros ? [s("line", { x1: cx, x2: cx, y1: cy + rayon, y2: bas })] : []), s("circle", { cx, cy, r: rayon }),
        ...(numeros ? [s("text", { x: cx, y: cy + 3.8 }, String(i + 1))] : []));
      return survol(marque, [e.nom, dateLongue(e.debut)]);
    }));
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "group",
      "aria-label": `Activité mensuelle de ${P.nom(d.id)} de ${moisLong(isoMois(sel.m0))} à ${moisLong(isoMois(sel.m1))} : prises de parole, votes et propositions. Les mêmes chiffres sont dans le tableau qui suit.` }, fond, dessin, zones, titres, marques);
    svg.addEventListener("click", versSection);
    boite.replaceChildren(svg);
    return { evs, mois, svg };
  }

  function listeEvenements(evs, svg, numeros) {
    return h("ol", { class: "evenements" }, evs.map((e, i) => {
      const li = h("li", {}, h("span", { class: "num" }, numeros ? String(i + 1) : ""),
        h("span", {}, h("time", { datetime: e.debut }, dateLongue(e.debut)), " ", e.nom, " ", e.url ? h("span", { class: "ref" }, "(", lien(e.url, "source"), ")") : null));
      const viser = (oui) => svg.querySelector(`[data-ev="${i}"]`)?.classList.toggle("vise", oui);
      li.addEventListener("pointerenter", () => viser(true));
      li.addEventListener("pointerleave", () => viser(false));
      return li;
    }));
  }

  // ---------- rows of the lists ----------
  const nomsThemes = (themes) => (etat.theme ? null : themes.map((t) => ix.themes[t][1]).join(", "));
  function lignePhrase(x) {
    return h("li", {}, h("time", { datetime: x.date }, dateLongue(x.date)),
      h("div", {}, h("blockquote", {}, `«\u00a0${sansGuillemets(x.texte)}\u00a0»`),
        h("small", {}, h("b", {}, co.formules[x.type]), nomsThemes(x.themes) ? `, ${nomsThemes(x.themes)}` : "", auNom(x), ", ", P.parole?.(x), lien(urlSeance(x.doc), "compte rendu"))));
  }
  function ligneExtrait(x) {
    return h("li", {}, h("time", { datetime: x.date }, dateLongue(x.date)),
      h("div", {}, h("blockquote", {}, "«\u00a0", x.cite[0], h("mark", {}, x.cite[1]), x.cite[2], "\u00a0»"),
        h("small", {}, "Extrait, sans formule explicite", nomsThemes(x.themes) ? `, ${nomsThemes(x.themes)}` : "", ", ", lien(urlSeance(x.doc), "compte rendu"))));
  }
  const TYPES_VOTES = { confiance: "Vote de confiance", declaration: "Vote sur une déclaration du Gouvernement" };
  function ligneVote(v) {
    const censure = v.type === "motion_censure";
    const issue = censure ? `${v.adopte ? "adoptée" : "rejetée"}, ${nombre(v.pour)} voix pour`
      : `${v.adopte ? "adopté" : "rejeté"} par l'Assemblée, ${phraseVotes(v.pour, v.contre, v.abst)}`;
    return h("li", {}, h("time", { datetime: v.date }, dateLongue(v.date)),
      h("div", {}, lien(urlScrutin(v), v.objet),
        h("small", {}, [TYPES_VOTES[v.type], v.lecture, issue].filter(Boolean).join(", "), v.loi ? h("span", {}, ", ", h("a", { href: `lois.html#loi=${v.loi}` }, `loi n° ${v.loi}`)) : null)),
      h("div", { class: "issue" }, P.positionVote(v, censure)));
  }
  function ligneProposition(t) {
    return h("li", {}, h("time", { datetime: t.date }, dateLongue(t.date)),
      h("div", {}, lien(t.url, t.titre), h("small", {}, `${TYPES_TEXTES[t.type]}, ${pluriel(t.signataires, "signataire")}`, P.auteurs?.(t))),
      h("div", { class: "issue" }, h("span", {}, P.roleSignature(t)),
        h("small", {}, t.loi ? h("a", { href: `lois.html#loi=${t.loi}` }, STATUTS.loi) : STATUTS[t.statut])));
  }

  // A list with choices above it, shown a few rows at a time. choix: [label, rows]
  function listeFiltrable(choix, ligne, vide) {
    const utiles = choix.filter(([, l]) => l.length);
    if (!utiles.length) return h("p", { class: "aide" }, vide);
    const zone = h("div", {});
    let [courant, montres] = [utiles[0], PAR_PAGE];
    const boutons = utiles.map((c) => h("button", { type: "button", class: "bouton", onclick: () => { [courant, montres] = [c, PAR_PAGE]; dessiner(); } }, `${c[0]} (${nombre(c[1].length)})`));
    function dessiner() {
      boutons.forEach((b, i) => b.setAttribute("aria-pressed", utiles[i] === courant));
      const reste = courant[1].length - montres;
      zone.replaceChildren(h("ol", { class: "suite carte" }, courant[1].slice(0, montres).map(ligne)),
        reste > 0 ? h("button", { type: "button", class: "bouton", onclick: () => { montres += 3 * PAR_PAGE; dessiner(); } }, `Afficher la suite (${nombre(reste)})`) : "");
    }
    dessiner();
    return h("div", {}, h("div", { class: "choix-vote" }, boutons), zone);
  }

  // ---------- one month, under the fresco ----------
  // volet: the part to show first (paroles, votes, censures, propositions), there even when empty
  function ouvrirMois(d, sel, m, volet = null, aller = false) {
    [etat.mois, etat.volet] = [m, volet];
    const x = comptesDuMois(sel, m);
    for (const z of document.querySelectorAll("#dessin .zone")) z.classList.toggle("choisie", +z.dataset.mois === m);
    const bloc = (nom, titre, lignes, ligne, { vide, avant = null, apres = null }) => (lignes.length || apres || nom === volet
      ? [h("h4", { "data-volet": nom }, titre), avant, lignes.length ? h("ol", { class: "suite" }, lignes.map(ligne)) : apres ? null : h("p", { class: "aide" }, vide), apres].filter(Boolean) : []);
    const pris = x.votes.filter(P.aVote);
    const absents = x.votes.length - pris.length;
    const evs = co.evenements.filter((e) => rangMois(e.debut) === m && (sel.theme < 0 || e.themes.includes(sel.theme)));
    const aller1 = (k, texte, nom) => h("button", { type: "button", class: "bouton", "aria-label": nom, disabled: m + k < sel.m0 || m + k > sel.m1, onclick: () => ouvrirMois(d, sel, m + k, volet, Boolean(volet)) }, texte);
    const contenu = [
      ...(evs.length ? [h("h4", {}, "Événements"), listeEvenements(evs, document.createElement("i"), false)] : []),
      ...bloc("paroles", "Prises de position", x.phrases, lignePhrase, { vide: "Aucune prise de position explicite ce mois-là." }),
      ...bloc("votes", "Votes sur l'ensemble des textes", pris, ligneVote,
        { vide: "Aucun texte mis au vote ce mois-là.", avant: P.sommeVotes?.(pris), apres: absents ? h("p", { class: "aide" }, `${P.mots.sansVote(absents)}.`) : null }),
      ...bloc("censures", "Motions de censure", [...x.censures].sort((a, b) => (b.p === "p") - (a.p === "p")), ligneVote, { vide: "Aucune motion de censure ce mois-là." }),
      ...bloc("propositions", "Propositions de loi et de résolution", [...x.signatures].sort((a, b) => b.fort - a.fort), ligneProposition, { vide: "Aucune proposition ce mois-là." }),
    ];
    $("mois").replaceChildren(h("div", { class: "tete-mois" }, h("h3", {}, majuscule(moisLong(isoMois(m)))),
      aller1(-1, "←", "Mois précédent"), aller1(1, "→", "Mois suivant"),
      h("button", { type: "button", class: "bouton", onclick: () => fermerMois() }, "Fermer")),
    h("p", { class: "aide" }, `${pluriel(x.passages, "prise")} de parole.`),
    ...(contenu.length ? contenu : [h("p", { class: "aide" }, "Ni vote, ni prise de position explicite, ni proposition ce mois-là.")]));
    $("mois").hidden = false;
    if (!aller) return;
    const cible = volet && $("mois").querySelector(`[data-volet="${volet}"]`);
    if (cible) cible.scrollIntoView({ behavior: defilement(), block: "start" });
    else $("mois").scrollIntoView({ behavior: defilement(), block: "nearest" });
  }
  function fermerMois() {
    [etat.mois, etat.volet] = [null, null];
    $("mois").hidden = true;
    for (const z of document.querySelectorAll("#dessin .zone.choisie")) z.classList.remove("choisie");
  }

  // ---------- summary, theme by theme ----------
  // Share of the theme in the speeches: a bar for them, a tick for all deputies
  function barrePart(r, echelle) {
    return h("div", { class: "part", role: "img", "aria-label": phraseParts(r) }, h("i", { style: `width:${Math.min(100, (r.part / echelle) * 100)}%` }),
      h("b", { style: `left:${Math.min(100, (r.ensemble / echelle) * 100)}%` }));
  }
  const listeTitres = (votes) => {
    const tries = [...votes].sort((a, b) => notoriete(b) - notoriete(a));
    const reste = tries.length - MAX_TITRES;
    return [...tries.slice(0, MAX_TITRES).flatMap((v, i) => [i ? " ; " : "", lien(urlScrutin(v), court(v.objet))]), reste > 0 ? ` ; et ${pluriel(reste, "autre")}` : ""];
  };
  // "Projet de loi relatif à l'aide à mourir" -> "aide à mourir", but "Projet de loi de
  // finances pour 2025" -> "loi de finances pour 2025"
  function court(objet) {
    const t = objet.replace(/^(projet|proposition) de (loi|résolution)( (organique|constitutionnelle|européenne))?( adoptée par le Sénat,?)? (visant à|relati(f|ve) (à la |à l'|aux |au |à )|tendant à|portant( sur)?|pour) ?/i, "")
      .replace(/^(projet|proposition) de (?=loi|résolution)/i, "").trim();
    return t.length > 110 ? `${t.slice(0, t.lastIndexOf(" ", 105))}…` : t;
  }

  function carteTheme(d, theme, echelle) {
    const sel = choisir(d, theme);
    const r = parts(d, sel);
    const votes = derniersVotes(sel.votes);
    const n = compter(votes);
    const exprimes = n.p + n.c + n.a;
    const cle = phraseCle(sel.phrases);
    return h("li", { class: "carte carte-theme" },
      h("h3", {}, h("a", { href: adresse(d.id, ix.themes[theme][0], etat.periode) }, ix.themes[theme][1])),
      h("p", {}, `${phrasePassages(sel)}${r ? ` : ${pct(r.part)} des siennes, ${pct(r.ensemble)} pour l'ensemble des députés` : ""}`),
      r ? barrePart(r, echelle) : null,
      P.carteParoles?.(sel),
      h("p", {}, exprimes ? `${pluriel(exprimes, "texte")} voté${exprimes > 1 ? "s" : ""} : ${phraseVotes(n.p, n.c, n.a)}` : votes.length ? "N'a voté sur aucun texte de ce thème" : "Aucun texte de ce thème mis au vote"),
      exprimes ? barre(n.p, n.a, n.c, exprimes, phraseVotes(n.p, n.c, n.a)) : null,
      P.carteVotes?.(votes),
      sel.signatures.length ? h("p", {}, P.phraseSignatures(sel.signatures)) : null,
      cle ? citation(cle) : null,
      h("p", { class: "voir" }, h("a", { href: adresse(d.id, ix.themes[theme][0], etat.periode) }, "Voir ce thème seul")));
  }

  function resumeThemes(d) {
    const lignes = ix.themes.map((_, t) => {
      const sel = choisir(d, t);
      const r = parts(d, sel);
      return { t, r, poids: somme(sel.passages, (x) => x.n), autres: sel.votes.filter((v) => v.p !== "-").length + sel.signatures.length + sel.phrases.length };
    }).filter((x) => x.poids + x.autres > 0).sort((a, b) => b.poids - a.poids || b.autres - a.autres);
    if (!lignes.length) return h("p", { class: "aide" }, "Aucune activité repérée sur les thèmes du site pendant cette période.");
    const echelle = Math.max(0.05, ...lignes.map((x) => Math.max(x.r?.part || 0, x.r?.ensemble || 0)));
    return h("div", {}, h("p", { class: "lede" }, P.mots.ledeThemes),
      lignes.some((x) => x.r) ? h("p", { class: "legende" }, h("span", {}, h("i", { class: "cle-part" }), "part du thème dans ses prises de parole"), h("span", {}, h("i", { class: "cle-repere" }), "ensemble des députés")) : null,
      legende(false), h("ul", { class: "themes" }, lignes.map((x) => carteTheme(d, x.t, echelle))));
  }

  // One theme, in sentences made of counts and titles
  function resumeTheme(d, sel) {
    const r = parts(d, sel);
    const votes = derniersVotes(sel.votes);
    const par = (p) => votes.filter((v) => v.p === p);
    // those that commit them most first, then the latest
    const propositions = [...sel.signatures].sort((a, b) => b.fort - a.fort || b.date.localeCompare(a.date)).slice(0, MAX_TITRES);
    const parType = ["soutien", "opposition", "vote", "demande"].map((t) => phraseCle(sel.phrases.filter((x) => x.type === t))).filter(Boolean);
    const cles = [...parType].sort((a, b) => Boolean(b.auNom) - Boolean(a.auNom)).slice(0, 3);
    const fait = (nom, ...corps) => h("div", { class: "fait" }, h("dt", {}, nom), h("dd", {}, corps));
    return h("dl", { class: "resume-theme carte" },
      fait("A dit", `${phrasePassages(sel)}.${r && sel.passages.length ? ` Ce thème occupe ${phraseParts(r)}.` : ""}`, cles.map(citation), P.plusParoles?.(sel)),
      fait("A voté", votes.length ? `${pluriel(votes.length, "texte")} mis au vote${P.mots.pendant} ; pour chacun, son dernier vote.` : `Aucun texte de ce thème mis au vote${P.mots.pendant}.`,
        h("ul", {}, [["p", "Pour"], ["c", "Contre"], ["a", "Abstention"], ["x", "Partagé"]].filter(([k]) => par(k).length)
          .map(([k, nom]) => h("li", {}, h("span", { class: `position pos-${k}` }, `${nom} (${par(k).length})`), " : ", listeTitres(par(k)))),
        par("-").length + par("n").length ? h("li", {}, h("span", { class: "position pos-v" }, `${P.mots.pasVote} (${par("-").length + par("n").length})`)) : null), P.plusVotes?.(votes)),
      fait("A proposé", sel.signatures.length ? `${P.phraseSignatures(sel.signatures)}.` : "Aucune proposition signée sur ce thème.",
        h("ul", {}, propositions.map((t) => h("li", {}, lien(t.url, t.titre), ` (${P.mentionSignature(t)}, ${dateLongue(t.date)}, ${STATUTS[t.statut]})`)))));
  }

  // ---------- the whole page ----------
  function tableauMois(mois) {
    const colonnes = ["Mois", "Prises de parole", "Positions explicites", "Pour", "Contre", "Abstention", "Censures votées", ...P.mots.colonnes];
    return h("details", { class: "donnees" }, h("summary", {}, "Les données en tableau"), h("div", {}, h("table", { class: "brut mensuel" },
      h("thead", {}, h("tr", {}, colonnes.map((c) => h("th", { scope: "col" }, c)))),
      h("tbody", {}, mois.map((x) => h("tr", {}, h("td", {}, moisLong(isoMois(x.m))),
        [x.passages, new Set(x.phrases.map((f) => f.doc)).size, x.p, x.c, x.a, x.censures.filter((v) => v.p === "p").length, x.signatures.length, x.signatures.filter((t) => t.fort).length]
          .map((v) => h("td", {}, nombre(v)))))))));
  }

  function dessinerFiche(d) {
    montre = d;
    const sel = choisir(d);
    const theme = sel.theme >= 0 ? ix.themes[sel.theme][1] : null;
    document.title = `${P.nom(d.id)}${theme ? `, ${theme}` : ""} : Paroles & Actes`;
    const recents = (l) => [...l].sort((a, b) => b.date.localeCompare(a.date));
    const phrases = recents(sel.phrases);
    const votes = recents(sel.votes);
    const signatures = recents(sel.signatures);
    const dessin = h("div", { id: "dessin", class: "carte" });
    const suites = h("div", {});
    const cle = (classe, texte, present) => (present ? h("span", {}, h("i", { class: classe }), texte) : null);
    const vote = (p) => sel.votes.some((v) => v.p === p);

    $("vue-fiche").replaceChildren(P.enTete(d),
      h("section", { id: "fresque" }, h("h2", {}, theme ? `${theme} : la fresque` : "La fresque"),
        h("p", { class: "lede" }, P.bilan(d, sel)), dessin,
        h("p", { class: "legende" }, cle("fonce", P.mots.fonce, true), cle("clair", P.mots.clair, true),
          cle("b-p", "pour", vote("p")), cle("b-c", "contre", vote("c")), cle("b-a", "abstention", vote("a")), cle("cle-ecart", P.mots.ecart, sel.votes.some((v) => v.ecart)),
          cle("creux", "motion pas votée", sel.censures.some((v) => v.p !== "p"))),
        h("div", { id: "mois", class: "carte", hidden: true }), suites),
      h("section", { id: "resume" }, h("h2", {}, theme ? `${theme} : en résumé` : "Ses positions, thème par thème"), theme ? resumeTheme(d, sel) : resumeThemes(d)),
      h("section", { id: "paroles" }, h("h2", {}, SECTIONS.paroles),
        h("p", { class: "lede" }, "Phrases dites en séance, repérées par leur formule. Le lien mène au compte rendu complet."),
        listeFiltrable([...(P.choixPhrases?.(phrases) || []), ["Toutes", phrases], ...Object.entries(co.formules).map(([t, nom]) => [nom, phrases.filter((x) => x.type === t)])], lignePhrase,
          `Aucune formule explicite repérée${theme ? " sur ce thème" : ""} pendant cette période.`),
        sel.extraits.length ? h("details", { class: "donnees", open: !phrases.length }, h("summary", {}, "Extraits sur les thèmes sans formule explicite"), h("div", { class: "libre" }, h("ol", { class: "suite carte" }, recents(sel.extraits).map(ligneExtrait)))) : null),
      h("section", { id: "votes" }, h("h2", {}, SECTIONS.votes),
        h("p", { class: "lede" }, "Scrutins publics sur l'ensemble d'un texte, votes de confiance et motions de censure."),
        listeFiltrable(P.choixVotes(votes, recents(sel.censures)), ligneVote,
        `Aucun scrutin${theme ? " sur ce thème" : ""}${P.mots.pendantPeriode}.`)),
      h("section", { id: "propositions" }, h("h2", {}, SECTIONS.propositions),
        h("p", { class: "lede" }, "Propositions de loi et de résolution, avec leur sort à ce jour."),
        listeFiltrable([...P.choixSignatures(signatures), ["Adoptées ou devenues loi", signatures.filter((t) => ["loi", "adoptee"].includes(t.statut))]], ligneProposition,
        `Aucune proposition signée${theme ? " sur ce thème" : ""} pendant cette période.`)),
      P.sections?.(d, sel, theme) || "");

    // the head of the month stays under the bar of the page, whose height depends on the width
    $("mois").style.setProperty("--barre", `${document.querySelector(".barre").offsetHeight}px`);
    // drawn once in the page: it needs its width
    const { evs, mois, svg } = dessinerFresque(d, sel, dessin);
    suites.replaceChildren(...(evs.length ? [theme ? listeEvenements(evs, svg, true)
      : h("details", { class: "donnees" }, h("summary", {}, `Les ${evs.length} événements de la chronologie`), h("div", {}, listeEvenements(evs, svg, false)))] : []), tableauMois(mois));
    if (etat.mois !== null && etat.mois >= sel.m0 && etat.mois <= sel.m1) ouvrirMois(d, sel, etat.mois, etat.volet);
  }

  // ---------- navigation ----------
  function lireAdresse() {
    const p = new URLSearchParams(location.hash.slice(1));
    return {
      id: P.trouver(p.get(P.cle)),
      theme: ix.themes.some((t) => t[0] === p.get("theme")) ? p.get("theme") : "",
      periode: ["16", "17", "12m"].includes(p.get("periode")) ? p.get("periode") : "",
    };
  }
  function charger(fichier, oubli) {
    const sc = h("script", { src: `donnees/${fichier}.js` });
    sc.onerror = () => $("vue-fiche").replaceChildren(h("p", { class: "lede" }, oubli));
    document.head.append(sc);
  }
  function naviguer() {
    const avant = etat;
    const lu = lireAdresse();
    etat = { ...lu, mois: lu.id === avant.id ? avant.mois : null, volet: lu.id === avant.id ? avant.volet : null };
    cacher();
    $("vue-liste").hidden = Boolean(etat.id);
    $("vue-fiche").hidden = !etat.id;
    $("reglages").hidden = !etat.id;
    $("sections").hidden = !etat.id;
    $("choix-theme").value = etat.theme;
    $("choix-periode").value = etat.periode;
    if (!etat.id) {
      document.title = `${P.titre} : Paroles & Actes`;
      if (!$("liste").childElementCount) P.dessinerListe();
      if (avant.id) scrollTo(0, 0);
      return;
    }
    if (etat.id !== avant.id) scrollTo(0, 0);
    if (co && cache[etat.id]) {
      dessinerFiche(cache[etat.id]);
      // a theme picked in the summary: back to the top of what it changes
      if (etat.id === avant.id && etat.theme !== avant.theme) $("fresque").scrollIntoView({ block: "start" });
      return;
    }
    $("vue-fiche").replaceChildren(h("p", { class: "lede" }, "Chargement…"));
    const oubli = "Les données de cette page sont introuvables. Relancer « make site ».";
    if (!co) charger("elus/commun", oubli);
    if (!cache[etat.id]) charger(`${P.dossier}/${etat.id}`, oubli);
  }
  const pret = () => { if (co && cache[etat.id]) dessinerFiche(cache[etat.id]); };

  // ---------- data received ----------
  function indexer(d) {
    ix = d;
    ix.elus = d.elus.map(personne);
    ix.parId = Object.fromEntries(ix.elus.map((p) => [p.id, p]));
    $("choix-theme").replaceChildren(h("option", { value: "" }, "Tous les thèmes"), ...ix.themes.map(([id, nom]) => h("option", { value: id }, nom)));
    $("pied").textContent = `Page générée le ${dateLongue(ix.genere)}, scrutins jusqu'au ${dateLongue(ix.dernier_vote)}, séances jusqu'au ${dateLongue(ix.derniere_seance)}. Source : Assemblée nationale (open data, Licence Ouverte). Méthode : docs/methodologie/${P.dossier}.md.`;
  }
  function commun(d) {
    co = d;
    co.scrutins = d.scrutins.map(texteVote);
    co.textes = d.textes.map(proposition);
    co.evenements = d.evenements.map(evenement);
    co.formules = Object.fromEntries(d.formules);
    co.scrutinsEvenements = new Set(co.evenements.map((e) => e.scrutin).filter((x) => x !== null));
    pret();
  }
  function recevoir(d) {
    cache[d.id] = d;
    if (etat.id === d.id) pret();
  }

  $("reglages").addEventListener("change", () => { location.hash = adresse(etat.id, $("choix-theme").value, $("choix-periode").value); });
  // the address holds who is shown, the theme and the period: links inside the page do not change it
  function versSection(e) {
    const { vers, choix } = e.target.closest("[data-vers]")?.dataset || {};
    const cible = vers && $(vers);
    if (!cible) return;
    e.preventDefault();
    cacher();
    // the list named by the link, else the first one
    if (choix !== undefined) [...cible.querySelectorAll(".choix-vote .bouton")].find((b) => b.textContent.startsWith(choix))?.click();
    cible.scrollIntoView({ behavior: defilement() });
  }
  $("sections").addEventListener("click", versSection);
  addEventListener("hashchange", () => ix && naviguer());
  let attente = null;
  let largeur = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === largeur) return;
    largeur = innerWidth;
    clearTimeout(attente);
    attente = setTimeout(() => montre && etat.id && dessinerFiche(montre), 150);
  });

  return {
    get ix() { return ix; }, get co() { return co; }, get etat() { return etat; },
    indexer, commun, recevoir, demarrer: naviguer, adresse, carteElu, circonscription, groupeIllustre, nomGroupe, rangGroupe,
    somme, compter, phrasePassages, listeTitres,
  };
};
