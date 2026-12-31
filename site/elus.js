// "Élus" tab: the list of the deputies, and one deputy at a time
// (#elu=PA720614&theme=retraites&periode=17). Data come as scripts (donnees/elus/*.js calling
// window.PA), written by analysis/construire_elus.py, which gives the order of the fields of
// each row. This page filters by theme and period, counts and draws: it never judges.
// All texts go through text nodes (titles and quotes are third-party data).
"use strict";

(() => {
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
  let ix = null; // list of the deputies
  let co = null; // votes, texts and events, shared by all
  let elu = null; // the deputy shown
  let etat = { elu: null, theme: "", periode: "", mois: null };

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
    const p = new URLSearchParams({ elu: id });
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
  const enEcart = (v) => ("pca".includes(v.p) && "pca".includes(v.g) && v.p !== v.g) || (v.p === "p" && v.g === "s");

  function choisir(d, theme = rangTheme()) {
    const [debut, fin] = bornes();
    const [m0, m1] = [rangMois(debut), rangMois(fin)];
    const garde = (x) => x.date >= debut && x.date <= fin && (theme < 0 || x.themes.includes(theme));
    const votes = [...d.votes].map((p, i) => ({ ...co.scrutins[i], p, g: d.votes_groupe[i], rang: i }))
      .filter((v) => v.p !== "." && garde(v));
    const signatures = d.signatures.map(([i, auteur]) => ({ ...co.textes[i], auteur })).filter(garde);
    const phrases = d.phrases.map(([date, doc, type, texte, gouv, themes]) => ({ date, doc, type, texte, gouv, themes })).filter(garde);
    const extraits = d.extraits.map(([t, date, doc, cite]) => ({ themes: [t], date, doc, cite })).filter(garde);
    const passages = d.passages.filter(([t, m]) => t === theme && m >= m0 && m <= m1).map(([, mois, gouv, n]) => ({ mois, gouv, n }));
    return {
      theme, debut, fin, m0, m1, signatures, phrases, extraits, passages,
      censures: votes.filter((v) => v.type === "motion_censure"),
      votes: votes.filter((v) => v.type !== "motion_censure"),
    };
  }

  const somme = (liste, f) => liste.reduce((a, x) => a + f(x), 0);
  const compter = (votes) => ({
    p: votes.filter((v) => v.p === "p").length, c: votes.filter((v) => v.p === "c").length,
    a: votes.filter((v) => v.p === "a").length,
  });
  // one vote per text: the last one the deputy took part in, else the last one
  function derniersVotes(votes) {
    const textes = new Map();
    for (const v of votes) {
      const deja = textes.get(v.texte);
      if (!deja || "pca".includes(v.p) || !"pca".includes(deja.p)) textes.set(v.texte, v);
    }
    return [...textes.values()];
  }
  // Share of a theme in the speeches of a deputy, and in those of all deputies the same
  // months. Speeches made as a minister are left out of both.
  function parts(d, sel) {
    if (sel.theme < 0) return null;
    const mois = new Map();
    for (const [t, m, gouv, n] of d.passages) if (t === -1 && !gouv && m >= sel.m0 && m <= sel.m1) mois.set(m, n);
    const total = somme([...mois.values()], (n) => n);
    if (total < MIN_PAROLES) return null;
    const tous = (t) => somme([...mois.keys()], (m) => co.ensemble[t]?.[m] || 0);
    return { part: somme(sel.passages.filter((x) => !x.gouv), (x) => x.n) / total, ensemble: tous(sel.theme) / Math.max(1, tous(-1)) };
  }
  // votes dated by an event of the chronology first, then those with the most voters
  const notoriete = (v) => (co.scrutinsEvenements.has(v.rang) ? 1e4 : 0) + v.pour + v.contre + v.abst;
  function phraseCle(phrases) {
    const bonnes = phrases.filter((x) => !x.gouv && x.texte.length <= 320);
    return [...(bonnes.length ? bonnes : phrases)]
      .sort((a, b) => RANG_FORMULES[a.type] - RANG_FORMULES[b.type] || b.date.localeCompare(a.date))[0];
  }

  // "226 prises de parole en séance, dont 213 au nom du Gouvernement"
  function phrasePassages(sel) {
    const [n, gouv] = [somme(sel.passages, (x) => x.n), somme(sel.passages.filter((x) => x.gouv), (x) => x.n)];
    if (!n) return "Aucune prise de parole en séance";
    return `${pluriel(n, "prise")} de parole en séance${!gouv ? "" : gouv === n ? ", au nom du Gouvernement" : `, dont ${nombre(gouv)} au nom du Gouvernement`}`;
  }
  const phraseParts = (r) => `${pct(r.part)} de ses prises de parole de député, contre ${pct(r.ensemble)} pour l'ensemble des députés aux mêmes mois`;
  const citation = (x) => h("blockquote", {}, `« ${sansGuillemets(x.texte)} »`,
    h("small", {}, `${co.formules[x.type]}, ${dateLongue(x.date)}${x.gouv ? ", au nom du Gouvernement" : ""}, `, lien(urlSeance(x.doc), "compte rendu")));
  const sansGuillemets = (t) => t.replace(/^[«\s]+|[»\s]+$/g, "");

  // ---------- list of the deputies ----------
  function carteElu(p) {
    const lieu = p.departement ? `${p.departement} (${p.num}-${p.circo})` : "";
    const carte = h("a", { href: adresse(p.id), class: "elu" }, vignette("personne", p.id, p.nomComplet, "moyenne"),
      h("span", {}, h("b", {}, p.nomComplet), h("small", {}, lieu), p.enFonction ? null : h("small", {}, "mandat terminé")));
    // the photo, larger; without a photo there is nothing to enlarge
    if (Bulle.fiche("personne", p.id)) survol(carte, [p.nomComplet, lieu], { type: "personne", id: p.id, nom: p.nomComplet, taille: "zoom" });
    return h("li", {}, carte);
  }
  function dessinerListe() {
    const mots = sansAccent($("recherche-elu").value).split(/\s+/).filter(Boolean);
    const groupe = $("filtre-groupe").value;
    const mandat = $("filtre-mandat").value;
    const choisis = ix.elus.filter((p) => {
      if (groupe && p.groupe !== groupe) return false;
      // a search looks everywhere, ended seats included
      if (mandat && !mots.length && String(p.enFonction) !== mandat) return false;
      const texte = sansAccent(`${p.nomComplet} ${p.departement || ""} ${p.num || ""} ${p.groupe} ${nomGroupe(p.groupe)}`);
      return mots.every((m) => texte.includes(m));
    });
    const parGroupe = new Map();
    for (const p of choisis) {
      if (!parGroupe.has(p.groupe)) parGroupe.set(p.groupe, []);
      parGroupe.get(p.groupe).push(p);
    }
    const ordre = [...parGroupe].sort(([a], [b]) => rangGroupe(a) - rangGroupe(b) || a.localeCompare(b));
    $("compte").textContent = choisis.length
      ? `${pluriel(choisis.length, "élu")}. Groupes rangés de la gauche à la droite de l'hémicycle.` : "Aucun élu ne correspond.";
    $("liste").replaceChildren(...ordre.map(([g, elus]) => h("section", { class: "groupe-elus" },
      h("h2", {}, groupeIllustre(g), h("small", {}, `${g === "NI" ? "" : `${g}, `}${elus.length}`)),
      h("ul", { class: "elus" }, elus.map(carteElu)))));
  }

  // ---------- one deputy: header ----------
  const groupeIllustre = (g) => [Bulle.fiche("groupe", g) ? vignette("groupe", g, nomGroupe(g)) : null, nomGroupe(g)];
  // Only the seats held since 2022 are known here: say so when there are several
  function phraseMandats(sieges) {
    const [debut, fin] = [sieges.at(-1)[3], sieges.at(-1)[4]];
    if (sieges.length === 1) return fin ? `Mandat du ${dateLongue(debut)} au ${dateLongue(fin)}` : `Siège depuis le ${dateLongue(debut)}`;
    return `Mandats depuis 2022 : ${sieges.map((f) => (f[4] ? `${moisLong(f[3])} à ${moisLong(f[4])}` : `depuis ${moisLong(f[3])}`)).join(", puis ")}`;
  }
  function enTete(p, d) {
    const gouv = d.fonctions.filter((f) => f[0] === "gouvernement");
    const groupes = d.fonctions.filter((f) => f[0] === "groupe" && f[1] !== "NI").map((f) => f[1]);
    const suite = groupes.filter((g, i) => g !== groupes[i - 1]);
    const faits = [
      phraseMandats(d.fonctions.filter((f) => f[0] === "siege")),
      p.enFonction && d.qualite === "Président" ? "Préside son groupe" : null,
      p.enFonction ? d.commission : null,
      suite.length > 1 ? `Groupes depuis 2022 : ${suite.join(", puis ")}` : null,
      gouv.length ? `Au Gouvernement : ${gouv.map((g) => `${g[2]} (${moisLong(g[3])}${g[4] ? ` à ${moisLong(g[4])}` : ", en cours"})`).join(" ; ")}` : null,
    ].filter(Boolean);
    return h("header", { class: "tete tete-elu" }, vignette("personne", p.id, p.nomComplet, "grande"),
      h("div", {}, h("p", { class: "retour" }, h("a", { href: "#" }, "Tous les députés")),
        h("h1", {}, p.nomComplet), " ", h("span", { class: "badge" }, "expérimental"),
        h("p", { class: "groupe-elu" }, h("span", { class: "avec-logo" }, groupeIllustre(p.groupe)), h("span", {}, circonscription(p))),
        h("p", { class: "faits" }, `${faits.join(". ")}.`),
        h("p", { class: "liens" }, lien(`https://www.assemblee-nationale.fr/dyn/deputes/${p.id}`, "Fiche de l'Assemblée nationale"))));
  }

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
    const titre = (texte, y) => dessin.append(s("text", { class: "titre-panneau", x: g, y }, texte));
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
    titre("Groupe et fonctions", y);
    y += 8;
    // two rows: ministers stay deputies for a month, and members of a group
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
    titre(sel.theme < 0 ? "Prises de parole en séance" : "Prises de parole en séance sur ce thème", y);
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
    titre("Votes sur l'ensemble des textes", y);
    if (vp + vc + va) {
      const u = Math.max(3, Math.min(9, 110 / (vp + vc)));
      y += 8 + Math.max(vp * u, 12);
      grad("pour", y - Math.max(0, (vp * u) / 2 - 4));
      if (vc) grad("contre", y + Math.max(11, (vc * u) / 2 + 4));
      for (const x of mois) {
        for (const [k, sens] of [["p", -1], ["c", 1]]) {
          // the votes against the majority of the group at the end of the pile, outlined
          const pile = x.votes.filter((v) => v.p === k).sort((a, b) => enEcart(a) - enEcart(b));
          pile.forEach((v, i) => brique(xm(x.m), y, i, u, sens, `v-${k}${enEcart(v) ? " ecart" : ""}`));
        }
      }
      ligne(y);
      y += Math.max(vc * u, 8);
      if (va) {
        const ua = Math.min(u, 6);
        y += 14 + va * ua;
        grad("abst.", y - Math.max(0, (va * ua) / 2 - 4));
        for (const x of mois) x.votes.filter((v) => v.p === "a").sort((a, b) => enEcart(a) - enEcart(b))
          .forEach((v, i) => brique(xm(x.m), y, i, ua, -1, `v-a${enEcart(v) ? " ecart" : ""}`));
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
      titre("Motions de censure", y);
      y += 8 + mc * u;
      for (const x of mois) [...x.censures].sort((a, b) => (b.p === "p") - (a.p === "p"))
        .forEach((v, i) => brique(xm(x.m), y, i, u, -1, v.p === "p" ? "fonce" : "creux"));
      ligne(y);
    }

    // texts signed
    y += 32;
    titre("Propositions de loi et de résolution", y);
    const ms = max((x) => x.signatures.length);
    if (ms) {
      const hs = 54;
      const u = Math.min(9, hs / ms);
      y += 8 + ms * u;
      for (const x of mois) {
        const siennes = x.signatures.filter((t) => t.auteur).length;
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
        x.signatures.length ? `${pluriel(x.signatures.length, "proposition")} signée${x.signatures.length > 1 ? "s" : ""}, dont ${x.signatures.filter((t) => t.auteur).length} en premier signataire` : null,
        "Cliquer pour le détail"]);
      zone.addEventListener("click", () => ouvrirMois(d, sel, x.m, true));
      return zone;
    }));
    const marques = s("g", {}, evs.map((e, i) => {
      const [cx, cy] = [xj(e.debut), haut + rayon + places[i] * saut];
      const marque = s("g", { class: numeros ? "ev" : "ev petit", "data-ev": i },
        ...(numeros ? [s("line", { x1: cx, x2: cx, y1: cy + rayon, y2: bas })] : []), s("circle", { cx, cy, r: rayon }),
        ...(numeros ? [s("text", { x: cx, y: cy + 3.8 }, String(i + 1))] : []));
      return survol(marque, [e.nom, dateLongue(e.debut)]);
    }));
    const p = ix.parId[d.id];
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img",
      "aria-label": `Activité mensuelle de ${p.nomComplet} de ${moisLong(isoMois(sel.m0))} à ${moisLong(isoMois(sel.m1))} : prises de parole, votes et propositions. Les mêmes chiffres sont dans le tableau qui suit.` }, fond, dessin, zones, marques);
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
      h("div", {}, h("blockquote", {}, `« ${sansGuillemets(x.texte)} »`),
        h("small", {}, h("b", {}, co.formules[x.type]), nomsThemes(x.themes) ? `, ${nomsThemes(x.themes)}` : "", x.gouv ? ", au nom du Gouvernement" : "", ", ", lien(urlSeance(x.doc), "compte rendu"))));
  }
  function ligneExtrait(x) {
    return h("li", {}, h("time", { datetime: x.date }, dateLongue(x.date)),
      h("div", {}, h("blockquote", {}, "« ", x.cite[0], h("mark", {}, x.cite[1]), x.cite[2], " »"),
        h("small", {}, "Extrait, sans formule explicite", nomsThemes(x.themes) ? `, ${nomsThemes(x.themes)}` : "", ", ", lien(urlSeance(x.doc), "compte rendu"))));
  }
  const TYPES_VOTES = { confiance: "Vote de confiance", declaration: "Vote sur une déclaration du Gouvernement" };
  function ligneVote(v) {
    const censure = v.type === "motion_censure";
    const position = censure ? h("span", { class: `position pos-${v.p === "p" ? "m" : "v"}` }, v.p === "p" ? "Votée" : "Pas votée")
      : v.p === "-" ? h("span", { class: "position pos-v" }, "N'a pas voté") : etiquettePosition(v.p);
    const groupe = enEcart(v)
      ? h("b", {}, censure ? "la majorité de son groupe ne l'a pas votée" : `son groupe : ${POSITIONS[v.g].toLowerCase()}`)
      : "pcas".includes(v.g) && "pca".includes(v.p) ? "comme son groupe" : null;
    const issue = censure ? `${v.adopte ? "adoptée" : "rejetée"}, ${nombre(v.pour)} voix pour`
      : `${v.adopte ? "adopté" : "rejeté"}, ${phraseVotes(v.pour, v.contre, v.abst)}`;
    return h("li", {}, h("time", { datetime: v.date }, dateLongue(v.date)),
      h("div", {}, lien(urlScrutin(v), v.objet),
        h("small", {}, [TYPES_VOTES[v.type], v.lecture, issue].filter(Boolean).join(", "), v.loi ? h("span", {}, ", ", h("a", { href: `lois.html#loi=${v.loi}` }, `loi n° ${v.loi}`)) : null)),
      h("div", { class: "issue" }, position, groupe ? h("small", {}, groupe) : null));
  }
  function ligneProposition(t) {
    return h("li", {}, h("time", { datetime: t.date }, dateLongue(t.date)),
      h("div", {}, lien(t.url, t.titre), h("small", {}, `${TYPES_TEXTES[t.type]}, ${pluriel(t.signataires, "signataire")}`)),
      h("div", { class: "issue" }, h("span", {}, t.auteur ? "Premier signataire" : "Cosignataire"),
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
  function ouvrirMois(d, sel, m, aller) {
    etat.mois = m;
    const x = comptesDuMois(sel, m);
    for (const z of document.querySelectorAll("#dessin .zone")) z.classList.toggle("choisie", +z.dataset.mois === m);
    const bloc = (titre, lignes, ligne) => (lignes.length ? [h("h4", {}, titre), h("ol", { class: "suite" }, lignes.map(ligne))] : []);
    const pris = [...x.votes.filter((v) => v.p !== "-"), ...x.censures.filter((v) => v.p === "p")];
    const absents = x.votes.filter((v) => v.p === "-").length;
    const evs = co.evenements.filter((e) => rangMois(e.debut) === m && (sel.theme < 0 || e.themes.includes(sel.theme)));
    const aller1 = (k, texte, nom) => h("button", { type: "button", class: "bouton", "aria-label": nom, disabled: m + k < sel.m0 || m + k > sel.m1, onclick: () => ouvrirMois(d, sel, m + k) }, texte);
    const contenu = [
      ...(evs.length ? [h("h4", {}, "Événements"), listeEvenements(evs, document.createElement("i"), false)] : []),
      ...bloc("Prises de position", x.phrases, lignePhrase), ...bloc("Votes", pris, ligneVote),
      ...bloc("Propositions", [...x.signatures].sort((a, b) => b.auteur - a.auteur), ligneProposition),
    ];
    $("mois").replaceChildren(h("div", { class: "tete-mois" }, h("h3", {}, majuscule(moisLong(isoMois(m)))),
      aller1(-1, "←", "Mois précédent"), aller1(1, "→", "Mois suivant"),
      h("button", { type: "button", class: "bouton", onclick: () => fermerMois() }, "Fermer")),
    h("p", { class: "aide" }, [`${pluriel(x.passages, "prise")} de parole`, absents ? `${pluriel(absents, "scrutin")} sans vote de sa part` : null].filter(Boolean).join(", "), "."),
    ...(contenu.length ? contenu : [h("p", { class: "aide" }, "Ni vote, ni prise de position explicite, ni proposition ce mois-là.")]));
    $("mois").hidden = false;
    if (aller) $("mois").scrollIntoView({ behavior: defilement(), block: "nearest" });
  }
  function fermerMois() {
    etat.mois = null;
    $("mois").hidden = true;
    for (const z of document.querySelectorAll("#dessin .zone.choisie")) z.classList.remove("choisie");
  }

  // ---------- summary, theme by theme ----------
  // Share of the theme in the speeches: a bar for the deputy, a tick for all deputies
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

  // "2 propositions en premier signataire, 14 cosignées"
  function phraseSignatures(signatures) {
    const auteur = signatures.filter((t) => t.auteur).length;
    const autres = signatures.length - auteur;
    if (!auteur) return `${pluriel(autres, "proposition")} cosignée${autres > 1 ? "s" : ""}, aucune en premier signataire`;
    return `${pluriel(auteur, "proposition")} en premier signataire${autres ? `, ${nombre(autres)} cosignée${autres > 1 ? "s" : ""}` : ""}`;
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
      h("p", {}, exprimes ? `${pluriel(exprimes, "texte")} voté${exprimes > 1 ? "s" : ""} : ${phraseVotes(n.p, n.c, n.a)}` : votes.length ? "N'a voté sur aucun texte de ce thème" : "Aucun texte de ce thème mis au vote"),
      exprimes ? barre(n.p, n.a, n.c, exprimes, phraseVotes(n.p, n.c, n.a)) : null,
      sel.signatures.length ? h("p", {}, phraseSignatures(sel.signatures)) : null,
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
    return h("div", {}, h("p", { class: "lede" }, "Les thèmes dont l'élu parle le plus viennent d'abord. Pour chacun : la place du thème dans ses prises de parole, son dernier vote sur chaque texte, ses propositions et la phrase récente la plus explicite. Cliquer sur un thème limite toute la page à ce thème."),
      lignes.some((x) => x.r) ? h("p", { class: "legende" }, h("span", {}, h("i", { class: "cle-part" }), "part du thème dans ses prises de parole"), h("span", {}, h("i", { class: "cle-repere" }), "ensemble des députés")) : null,
      legende(false), h("ul", { class: "themes" }, lignes.map((x) => carteTheme(d, x.t, echelle))));
  }

  // One theme, in sentences made of counts and titles
  function resumeTheme(d, sel) {
    const r = parts(d, sel);
    const votes = derniersVotes(sel.votes);
    const par = (p) => votes.filter((v) => v.p === p);
    // those they carry first, then the latest
    const propositions = [...sel.signatures].sort((a, b) => b.auteur - a.auteur || b.date.localeCompare(a.date)).slice(0, MAX_TITRES);
    const cles = ["soutien", "opposition", "vote", "demande"].map((t) => phraseCle(sel.phrases.filter((x) => x.type === t))).filter(Boolean).slice(0, 3);
    const fait = (nom, ...corps) => h("div", { class: "fait" }, h("dt", {}, nom), h("dd", {}, corps));
    return h("dl", { class: "resume-theme carte" },
      fait("A dit", `${phrasePassages(sel)}.${r && sel.passages.length ? ` Ce thème occupe ${phraseParts(r)}.` : ""}`, cles.map(citation)),
      fait("A voté", votes.length ? `${pluriel(votes.length, "texte")} mis au vote pendant son mandat ; pour chacun, son dernier vote.` : "Aucun texte de ce thème mis au vote pendant son mandat.",
        h("ul", {}, [["p", "Pour"], ["c", "Contre"], ["a", "Abstention"]].filter(([k]) => par(k).length)
          .map(([k, nom]) => h("li", {}, h("span", { class: `position pos-${k}` }, `${nom} (${par(k).length})`), " : ", listeTitres(par(k)))),
        par("-").length + par("n").length ? h("li", {}, h("span", { class: "position pos-v" }, `N'a pas voté (${par("-").length + par("n").length})`)) : null)),
      fait("A proposé", sel.signatures.length ? `${phraseSignatures(sel.signatures)}.` : "Aucune proposition signée sur ce thème.",
        h("ul", {}, propositions.map((t) => h("li", {}, lien(t.url, t.titre), ` (${t.auteur ? "premier signataire" : "cosignée"}, ${dateLongue(t.date)}, ${STATUTS[t.statut]})`)))));
  }

  // ---------- one deputy: the whole page ----------
  function phraseBilan(d, sel) {
    const n = compter(sel.votes);
    const exprimes = n.p + n.c + n.a;
    const presence = somme(sel.votes, (v) => (v.pour + v.contre + v.abst) / 577) / Math.max(1, sel.votes.length);
    const avecGroupe = sel.votes.filter((v) => "pca".includes(v.p) && "pca".includes(v.g));
    const ecarts = avecGroupe.filter(enEcart).length;
    const morceaux = [phrasePassages(sel),
      sel.votes.length ? `${pluriel(exprimes, "vote")} sur ${pluriel(sel.votes.length, "scrutin")} (${pct(exprimes / sel.votes.length)} ; moyenne des députés aux mêmes scrutins : ${pct(presence)})` : "aucun scrutin pendant son mandat",
      sel.signatures.length ? phraseSignatures(sel.signatures) : "aucune proposition signée"];
    return `${morceaux.join("\u00a0; ")}.${avecGroupe.length ? ` ${ecarts ? `${nombre(ecarts)} ${ecarts > 1 ? "votes diffèrent" : "vote diffère"}` : "Aucun de ses votes ne diffère"} de la majorité de son groupe.` : ""}`;
  }

  function tableauMois(mois) {
    const colonnes = ["Mois", "Prises de parole", "Positions explicites", "Pour", "Contre", "Abstention", "Censures votées", "Propositions signées", "dont premier signataire"];
    return h("details", { class: "donnees" }, h("summary", {}, "Les données en tableau"), h("div", {}, h("table", { class: "brut mensuel" },
      h("thead", {}, h("tr", {}, colonnes.map((c) => h("th", { scope: "col" }, c)))),
      h("tbody", {}, mois.map((x) => h("tr", {}, h("td", {}, moisLong(isoMois(x.m))),
        [x.passages, new Set(x.phrases.map((f) => f.doc)).size, x.p, x.c, x.a, x.censures.filter((v) => v.p === "p").length, x.signatures.length, x.signatures.filter((t) => t.auteur).length]
          .map((v) => h("td", {}, nombre(v)))))))));
  }

  function dessinerElu(d) {
    elu = d;
    const p = ix.parId[d.id];
    const sel = choisir(d);
    const theme = sel.theme >= 0 ? ix.themes[sel.theme][1] : null;
    document.title = `${p.nomComplet}${theme ? `, ${theme}` : ""} : Paroles & Actes`;
    const recents = (l) => [...l].sort((a, b) => b.date.localeCompare(a.date));
    const phrases = recents(sel.phrases);
    const votes = recents(sel.votes);
    const exprimes = votes.filter((v) => "pcan".includes(v.p));
    const signatures = recents(sel.signatures);
    const dessin = h("div", { id: "dessin", class: "carte" });
    const suites = h("div", {});
    const cle = (classe, texte, present) => (present ? h("span", {}, h("i", { class: classe }), texte) : null);
    const vote = (p) => sel.votes.some((v) => v.p === p);

    $("vue-elu").replaceChildren(enTete(p, d),
      h("section", { id: "fresque" }, h("h2", {}, theme ? `${theme} : la fresque` : "La fresque"),
        h("p", { class: "lede" }, phraseBilan(d, sel)), dessin,
        h("p", { class: "legende" }, cle("fonce", "position explicite, motion votée ou premier signataire", true), cle("clair", "autre prise de parole ou cosignature", true),
          cle("b-p", "pour", vote("p")), cle("b-c", "contre", vote("c")), cle("b-a", "abstention", vote("a")), cle("cle-ecart", "différent de la majorité de son groupe", sel.votes.some(enEcart)),
          cle("creux", "motion pas votée", sel.censures.some((v) => v.p !== "p"))),
        h("div", { id: "mois", class: "carte", hidden: true }), suites),
      h("section", { id: "resume" }, h("h2", {}, theme ? `${theme} : en résumé` : "Ses positions, thème par thème"), theme ? resumeTheme(d, sel) : resumeThemes(d)),
      h("section", { id: "paroles" }, h("h2", {}, "Ses prises de position"),
        h("p", { class: "lede" }, "Phrases dites en séance, repérées par leur formule. Le lien mène au compte rendu complet."),
        listeFiltrable([["Toutes", phrases], ...Object.entries(co.formules).map(([t, nom]) => [nom, phrases.filter((x) => x.type === t)])], lignePhrase,
          `Aucune formule explicite repérée${theme ? " sur ce thème" : ""} pendant cette période.`),
        sel.extraits.length ? h("details", { class: "donnees", open: !phrases.length }, h("summary", {}, "Extraits sur les thèmes sans formule explicite"), h("div", { class: "libre" }, h("ol", { class: "suite carte" }, recents(sel.extraits).map(ligneExtrait)))) : null),
      h("section", { id: "votes" }, h("h2", {}, "Ses votes"),
        h("p", { class: "lede" }, "Scrutins publics sur l'ensemble d'un texte, votes de confiance et motions de censure."),
        listeFiltrable([["A pris part", exprimes], ["Pour", votes.filter((v) => v.p === "p")], ["Contre", votes.filter((v) => v.p === "c")], ["Abstention", votes.filter((v) => v.p === "a")],
          ["Autrement que son groupe", votes.filter(enEcart)], ["Motions de censure", recents(sel.censures)], ["N'a pas voté", votes.filter((v) => v.p === "-")]], ligneVote,
        `Aucun scrutin${theme ? " sur ce thème" : ""} pendant son mandat et cette période.`)),
      h("section", { id: "propositions" }, h("h2", {}, "Ses propositions"),
        h("p", { class: "lede" }, "Propositions de loi et de résolution, avec leur sort à ce jour."),
        listeFiltrable([["Premier signataire", signatures.filter((t) => t.auteur)], ["Cosignées", signatures.filter((t) => !t.auteur)],
          ["Adoptées ou devenues loi", signatures.filter((t) => ["loi", "adoptee"].includes(t.statut))]], ligneProposition,
        `Aucune proposition signée${theme ? " sur ce thème" : ""} pendant cette période.`)));

    // drawn once in the page: it needs its width
    const { evs, mois, svg } = dessinerFresque(d, sel, dessin);
    suites.replaceChildren(...(evs.length ? [theme ? listeEvenements(evs, svg, true)
      : h("details", { class: "donnees" }, h("summary", {}, `Les ${evs.length} événements de la chronologie`), h("div", {}, listeEvenements(evs, svg, false)))] : []), tableauMois(mois));
    if (etat.mois !== null && etat.mois >= sel.m0 && etat.mois <= sel.m1) ouvrirMois(d, sel, etat.mois);
  }

  // ---------- navigation ----------
  function lireAdresse() {
    const p = new URLSearchParams(location.hash.slice(1));
    const id = p.get("elu");
    return {
      elu: ix.parId[id] ? id : null,
      theme: ix.themes.some((t) => t[0] === p.get("theme")) ? p.get("theme") : "",
      periode: ["16", "17", "12m"].includes(p.get("periode")) ? p.get("periode") : "",
    };
  }
  function charger(fichier, oubli) {
    const sc = h("script", { src: `donnees/elus/${encodeURIComponent(fichier)}.js` });
    sc.onerror = () => $("vue-elu").replaceChildren(h("p", { class: "lede" }, oubli));
    document.head.append(sc);
  }
  function naviguer() {
    const avant = etat;
    const lu = lireAdresse();
    etat = { ...lu, mois: lu.elu === avant.elu ? avant.mois : null };
    cacher();
    $("vue-liste").hidden = Boolean(etat.elu);
    $("vue-elu").hidden = !etat.elu;
    $("reglages").hidden = !etat.elu;
    $("sections").hidden = !etat.elu;
    $("choix-theme").value = etat.theme;
    $("choix-periode").value = etat.periode;
    if (!etat.elu) {
      document.title = "Élus : Paroles & Actes";
      if (!$("liste").childElementCount) dessinerListe();
      if (avant.elu) scrollTo(0, 0);
      return;
    }
    if (etat.elu !== avant.elu) scrollTo(0, 0);
    if (co && cache[etat.elu]) {
      dessinerElu(cache[etat.elu]);
      // a theme picked in the summary: back to the top of what it changes
      if (etat.elu === avant.elu && etat.theme !== avant.theme) $("fresque").scrollIntoView({ block: "start" });
      return;
    }
    $("vue-elu").replaceChildren(h("p", { class: "lede" }, "Chargement…"));
    const oubli = "Les données de cet élu sont introuvables. Relancer « make site ».";
    if (!co) charger("commun", oubli);
    if (!cache[etat.elu]) charger(etat.elu, oubli);
  }
  const pret = () => { if (co && cache[etat.elu]) dessinerElu(cache[etat.elu]); };

  window.PA = {
    images: Bulle.charger,
    elus(d) {
      ix = d;
      ix.elus = d.elus.map(personne);
      ix.parId = Object.fromEntries(ix.elus.map((p) => [p.id, p]));
      $("choix-theme").replaceChildren(h("option", { value: "" }, "Tous les thèmes"), ...ix.themes.map(([id, nom]) => h("option", { value: id }, nom)));
      const groupes = Object.keys(ix.groupes).sort((a, b) => rangGroupe(a) - rangGroupe(b) || a.localeCompare(b));
      $("filtre-groupe").append(...groupes.map((g) => h("option", { value: g }, g === "NI" ? "Non-inscrits (NI)" : `${nomGroupe(g)} (${g})`)));
      $("pied").textContent = `Page générée le ${dateLongue(ix.genere)}, scrutins jusqu'au ${dateLongue(ix.dernier_vote)}, séances jusqu'au ${dateLongue(ix.derniere_seance)}. Source : Assemblée nationale (open data, Licence Ouverte). Méthode : docs/methodologie/elus.md.`;
      naviguer();
    },
    elusCommun(d) {
      co = d;
      co.scrutins = d.scrutins.map(texteVote);
      co.textes = d.textes.map(proposition);
      co.evenements = d.evenements.map(evenement);
      co.formules = Object.fromEntries(d.formules);
      co.scrutinsEvenements = new Set(co.evenements.map((e) => e.scrutin).filter((x) => x !== null));
      pret();
    },
    elu(d) {
      cache[d.id] = d;
      if (etat.elu === d.id) pret();
    },
  };

  $("filtres").addEventListener("submit", (e) => e.preventDefault());
  $("filtres").addEventListener("input", dessinerListe);
  $("reglages").addEventListener("change", () => { location.hash = adresse(etat.elu, $("choix-theme").value, $("choix-periode").value); });
  // the address holds the deputy, the theme and the period: links inside the page do not change it
  $("sections").addEventListener("click", (e) => {
    const cible = $(e.target.dataset?.vers);
    if (!cible) return;
    e.preventDefault();
    cible.scrollIntoView({ behavior: defilement() });
  });
  addEventListener("hashchange", () => ix && naviguer());
  let attente = null;
  let largeur = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === largeur) return;
    largeur = innerWidth;
    clearTimeout(attente);
    attente = setTimeout(() => elu && etat.elu && dessinerElu(elu), 150);
  });
})();
