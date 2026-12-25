// "Lois" tab: the list of the laws, and one law at a time (#loi=2026-1238). Data come as
// scripts (donnees/lois/*.js calling window.PA), written by analysis/construire_lois.py,
// which gives the order of the fields of each row. Counts are official; the only things
// worked out here are shares of a group and "against the majority of the group".
// All texts go through text nodes (titles and statements are third-party data).
"use strict";

(() => {
  const PAR_PAGE = 60; // laws shown at once
  const VOTES_PAR_PAGE = 40;

  const $ = (id) => document.getElementById(id);
  const cache = {};
  let ix = null;
  let montrees = PAR_PAGE;

  // ---------- helpers (same as app.js) ----------
  const SVG = "http://www.w3.org/2000/svg";
  function h(tag, attrs, ...enfants) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    el.append(...enfants.flat().filter((x) => x !== null && x !== undefined && x !== false));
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
  const pct = (p) => new Intl.NumberFormat("fr-FR", { style: "percent", maximumFractionDigits: 0 }).format(p);
  const premier = (texte) => texte.replace(/^1 /, "1er ");
  const jour = (iso) => new Date(iso + "T12:00:00");
  const dateLongue = (iso) => premier(jour(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" }));
  const dateCourte = (iso) => premier(jour(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short" }));
  const moisLong = (iso) => jour(iso).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
  const majuscule = (t) => t.charAt(0).toUpperCase() + t.slice(1);
  const pluriel = (n, mot, fin = "s") => `${nombre(n)} ${mot}${n > 1 ? fin : ""}`;
  const sansAccent = (t) => t.normalize("NFD").replace(/\p{M}/gu, "").replace(/[’']/g, "'").toLowerCase().trim();
  const hote = (url) => { try { return new URL(url).protocol.startsWith("http") ? url : null; } catch { return null; } };
  const lien = (url, texte) => (hote(url) ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, texte) : texte);
  const adresseLoi = (numero) => `#loi=${numero}`;

  // names that show a portrait or a logo when pointed at (bulle.js)
  const { cacher, survol, vignette, avecLogo } = Bulle;
  const logo = (nom) => ({ type: "groupe", id: nom, nom });
  const survolPersonne = (el, ref, nom, ...lignes) => survol(el, [nom, ...lignes], { type: "personne", id: ref, nom });

  // ---------- votes: words and bars ----------
  const MODES = { scrutin: "scrutin public", main_levee: "main levée", article_49_3: "article 49.3, sans vote" };
  const POSITIONS = { p: "Pour", c: "Contre", a: "Abstention", n: "Non-votant" };
  const TYPES = {
    ensemble: "Ensemble du texte", article: "Article", amendement: "Amendement",
    sous_amendement: "Sous-amendement", motion_procedure: "Motion", partie_texte: "Partie du texte",
    credits_mission: "Crédits d'une mission", motion_censure: "Motion de censure", procedure: "Procédure", autre: "Autre",
  };
  const etiquettePosition = (p) => h("span", { class: `position pos-${p || "x"}` }, p ? POSITIONS[p] : "Partagé");

  // One horizontal bar: for, abstentions, against, then the members who did not vote
  function barre(pour, abst, contre, total, titre) {
    const reste = Math.max(0, total - pour - abst - contre);
    const parts = [["p", pour], ["a", abst], ["c", contre], ["v", reste]].filter(([, n]) => n > 0);
    return h("div", { class: "barre-vote", role: "img", "aria-label": titre },
      parts.map(([k, n]) => h("i", { class: `b-${k}`, style: `flex-grow:${n}` })));
  }
  const phraseVotes = (p, c, a) => `${nombre(p)} pour, ${nombre(c)} contre, ${pluriel(a, "abstention")}`;
  const legende = (absents) => h("p", { class: "legende" },
    [["b-p", "pour"], ["b-a", "abstention"], ["b-c", "contre"], absents ? ["b-v", "n'ont pas voté"] : null]
      .filter(Boolean).map(([k, t]) => h("span", {}, h("i", { class: k }), t)));

  // ---------- list ----------
  const champs = (l) => ({ numero: l[0], titre: l[1], date: l[2], accord: l[3], origine: l[4], mode: l[5], pour: l[6], contre: l[7], abst: l[8], objet: l[9], resume: l[10] });
  function filtrees() {
    const mots = sansAccent($("recherche-loi").value).split(/\s+/).filter(Boolean);
    const origine = $("filtre-origine").value;
    const mode = $("filtre-mode").value;
    return ix.lois.map(champs).filter((l) => {
      if (mode && l.mode !== mode) return false;
      if (origine === "accord" ? !l.accord : origine && (l.accord || l.origine !== origine)) return false;
      // a search looks everywhere: agreements are only left out of the plain list
      if (!origine && l.accord && !mots.length) return false;
      const texte = sansAccent(`${l.numero} ${l.titre} ${l.objet} ${l.resume || ""} ${dateLongue(l.date)}`);
      return mots.every((m) => texte.includes(m));
    });
  }

  function dessinerMois() {
    const lois = ix.lois.map(champs);
    const compte = {};
    for (const l of lois) (compte[l.date.slice(0, 7)] ||= []).push(l);
    const cles = Object.keys(compte).sort();
    const num = (c) => +c.slice(0, 4) * 12 + +c.slice(5, 7) - 1;
    const m0 = num(cles[0]);
    const m1 = num(cles.at(-1));
    const boite = $("par-mois");
    const W = Math.max(300, boite.clientWidth - 40);
    const g = 26;
    const H = 130;
    const bas = H - 20;
    const pas = (W - g) / (m1 - m0 + 1);
    const max = Math.max(...Object.values(compte).map((x) => x.length));
    const haut = Math.ceil(max / 5) * 5;
    const y = (n) => 8 + (bas - 8) * (1 - n / haut);
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": `Nombre de lois promulguées par mois, de ${moisLong(cles[0] + "-01")} à ${moisLong(cles.at(-1) + "-01")}` });
    for (const v of [0, haut / 2, haut]) {
      svg.append(s("line", { class: v ? "grille" : "base", x1: g, x2: W, y1: y(v), y2: y(v) }));
      if (Number.isInteger(v)) svg.append(s("text", { class: "grad", x: g - 6, y: y(v) + 4, "text-anchor": "end" }, String(v)));
    }
    for (let m = m0; m <= m1; m++) {
      const cle = `${Math.floor(m / 12)}-${String((m % 12) + 1).padStart(2, "0")}`;
      const x = g + (m - m0) * pas;
      const du = compte[cle] || [];
      const accords = du.filter((l) => l.accord).length;
      if (du.length) svg.append(s("rect", { class: "mois", x: x + 1, y: y(du.length), width: Math.max(1, pas - 2), height: bas - y(du.length), rx: Math.min(2, pas / 4) }));
      if (m % 12 === 0) svg.append(s("text", { class: "grad", x: x + pas / 2, y: H - 4, "text-anchor": "middle" }, String(m / 12)));
      const zone = s("rect", { class: "zone", x, y: 0, width: pas, height: bas });
      survol(zone, [majuscule(moisLong(`${cle}-01`)), pluriel(du.length, "loi"), ...(accords ? [`dont ${pluriel(accords, "accord")} ${accords > 1 ? "internationaux" : "international"}`] : [])]);
      zone.addEventListener("click", () => allerAuMois(cle));
      svg.append(zone);
    }
    boite.replaceChildren(svg);
  }

  function dessinerVueListe() {
    dessinerListe();
    if (!$("vue-mois").hidden) dessinerMois();
  }

  const defilement = () => (matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth");
  function allerAuMois(cle) {
    const lois = filtrees();
    const rang = lois.findIndex((l) => l.date.slice(0, 7) <= cle);
    if (rang < 0) return;
    if (rang >= montrees) montrees = rang + PAR_PAGE;
    dessinerListe();
    const cible = $(`mois-${lois[rang].date.slice(0, 7)}`);
    cible?.scrollIntoView({ behavior: defilement() });
  }

  function ligneLoi(l) {
    const vote = l.mode === "scrutin" && l.pour !== null
      ? h("div", { class: "vote-resume" }, barre(l.pour, l.abst, l.contre, l.pour + l.abst + l.contre, phraseVotes(l.pour, l.contre, l.abst)),
        h("small", {}, phraseVotes(l.pour, l.contre, l.abst)))
      : h("div", { class: "vote-resume" }, h("small", {}, l.mode === "main_levee" ? "Adoptée à main levée" : "Adoptée sans vote (49.3)"));
    return h("li", {}, h("time", { datetime: l.date }, dateCourte(l.date)),
      h("div", {}, h("a", { href: adresseLoi(l.numero), class: "titre-loi" }, l.titre),
        l.resume ? h("p", { class: "resume-loi" }, l.resume) : null,
        h("small", {}, `n° ${l.numero}, ${l.accord ? "accord international" : l.origine === "projet" ? "projet du Gouvernement" : "proposition de parlementaires"}`)),
      vote);
  }

  function dessinerListe() {
    const lois = filtrees();
    // while searching, the results come right under the search box
    $("vue-mois").hidden = Boolean($("recherche-loi").value.trim());
    const visibles = lois.slice(0, montrees);
    const parMois = new Map();
    for (const l of visibles) {
      const cle = l.date.slice(0, 7);
      if (!parMois.has(cle)) parMois.set(cle, []);
      parMois.get(cle).push(l);
    }
    $("liste").replaceChildren(...[...parMois].map(([cle, du]) => h("section", { class: "mois-lois", id: `mois-${cle}` },
      h("h3", {}, majuscule(moisLong(`${cle}-01`))), h("ol", { class: "lois carte" }, du.map(ligneLoi)))));
    const masques = !$("filtre-origine").value && !$("recherche-loi").value.trim() ? ix.lois.filter((l) => l[3]).length : 0;
    $("compte").textContent = lois.length
      ? `${pluriel(lois.length, "loi")}${masques ? ` (${masques} lois approuvant un accord international ne sont pas affichées)` : ""}.`
      : "Aucune loi ne correspond.";
    $("plus").hidden = lois.length <= montrees;
  }

  // ---------- one law ----------
  const nomChambre = { "Assemblée nationale": "l'Assemblée", "Sénat": "le Sénat", "Congrès du Parlement": "le Congrès" };
  function lecture(code) {
    if (code === "CMP") return "texte de la commission mixte paritaire";
    if (/NLEC$/.test(code || "")) return "nouvelle lecture";
    if (/LDEF$/.test(code || "")) return "lecture définitive";
    const n = (code || "").match(/^(?:AN|SN)(\d)$/)?.[1];
    return n ? `${n === "1" ? "1re" : `${n}e`} lecture` : null;
  }
  function phraseEtape([, type, chambre, code, resultat], loi) {
    if (type === "depot") return [`Dépôt ${chambre === "Sénat" ? "au Sénat" : "à l'Assemblée"}`, loi.origine === "projet" ? "par le Gouvernement" : null];
    if (type === "cmp") return ["Commission mixte paritaire", resultat === "Accord" ? "députés et sénateurs trouvent un accord" : resultat === "Désaccord" ? "pas d'accord entre députés et sénateurs" : resultat];
    if (type === "conseil_constitutionnel") return ["Conseil constitutionnel", resultat ? resultat.toLowerCase() : "décision rendue"];
    if (type === "promulgation") return ["Promulgation", `publiée au Journal officiel du ${dateLongue(loi.publication || loi.date)}`];
    let issue = (resultat || "décision").replace(/, dans les conditions prévues.*$/, "").toLowerCase();
    if (/49, alinéa 3/i.test(resultat || "")) issue = /rejet/.test(resultat) ? "rejeté après une motion de censure" : "adopté sans vote, article 49.3";
    else if (/^modifi/.test(issue)) issue = "adopté avec modifications";
    else issue = issue.replace("adoptée", "adopté").replace("rejetée", "rejeté");
    return [chambre, `${issue}${lecture(code) ? `, ${lecture(code)}` : ""}`];
  }

  const presentsGroupe = (g) => g[1] + g[2] + g[3];
  // The logo is already in the row: the bubble only has the text
  function tableGroupes(loi, sc) {
    const groupes = sc[11];
    if (sc[4] === "motion_censure") {
      const pour = groupes.filter((g) => g[1]);
      return h("div", {}, h("p", { class: "aide" }, "Seuls les votes pour la censure sont comptés : ne pas voter revient à s'y opposer."),
        h("table", { class: "brut" }, h("thead", {}, h("tr", {}, ["Groupe", "", "Ont voté la censure"].map((t) => h("th", { scope: "col" }, t)))),
          h("tbody", {}, pour.map((g) => {
            const [nom, long] = loi.groupes[g[0]];
            const voix = `${nombre(g[1])} sur ${nombre(g[5])}`;
            return survol(h("tr", {}, h("td", {}, avecLogo("groupe", nom, nom)), h("td", {}, long), h("td", {}, voix)),
              [long, `Ont voté la censure : ${voix}`]);
          }))));
    }
    if (!groupes.length) return h("p", { class: "aide" }, "La source ne donne pas le détail de ce vote par groupe.");
    return h("table", { class: "comparer votes-groupes" },
      h("thead", {}, h("tr", {}, ["Groupe", "Position", "Votes, sur l'effectif du groupe", "Votants", "Cohésion"].map((t, i) =>
        h("th", { scope: "col", class: i > 2 ? "nb" : null }, t)))),
      h("tbody", {}, groupes.map((g) => {
        const [nom, long] = loi.groupes[g[0]];
        const detail = `${long} : ${phraseVotes(g[1], g[2], g[3])}, ${pluriel(Math.max(0, g[5] - presentsGroupe(g)), "membre")} n'${g[5] - presentsGroupe(g) > 1 ? "ont" : "a"} pas voté`;
        return survol(h("tr", {}, h("th", { scope: "row" }, h("div", { class: "avec-vignette" }, vignette("groupe", nom, nom), h("div", {}, nom, h("small", {}, long)))),
          h("td", {}, !presentsGroupe(g) ? "Aucun votant" : nom === "NI" ? "" : etiquettePosition(g[6])),
          h("td", { class: "large" }, barre(g[1], g[3], g[2], g[5], detail)),
          h("td", { class: "nb" }, `${nombre(presentsGroupe(g))} sur ${nombre(g[5])}`),
          h("td", { class: "nb" }, g[7] === null ? "–" : pct(g[7]))),
        [long, phraseVotes(g[1], g[2], g[3]), `${pluriel(presentsGroupe(g), "votant")} sur ${pluriel(g[5], "membre")}`]);
      })));
  }

  function tableDeputes(loi, sc) {
    const votes = loi.votes[sc[0]];
    if (!votes) return null;
    const majorite = Object.fromEntries(sc[11].map((g) => [g[0], g[6]]));
    const ecart = (v) => v[3] !== "n" && majorite[v[2]] && v[3] !== majorite[v[2]];
    const corps = h("tbody", {});
    const info = h("p", { class: "aide", role: "status" });
    const nom = h("input", { type: "search", autocomplete: "off", placeholder: "Nom d'un député" });
    const groupe = h("select", {}, h("option", { value: "" }, "Tous les groupes"), sc[11].map((g) => h("option", { value: g[0] }, loi.groupes[g[0]][0])));
    const position = h("select", {}, h("option", { value: "" }, "Toutes les positions"), Object.entries(POSITIONS).map(([k, t]) => h("option", { value: k }, t)));
    const seuls = h("input", { type: "checkbox" });
    function remplir() {
      const mots = sansAccent(nom.value);
      const gardes = votes.filter((v) => (!mots || sansAccent(v[1]).includes(mots)) && (!groupe.value || v[2] === groupe.value)
        && (!position.value || v[3] === position.value) && (!seuls.checked || ecart(v)));
      corps.replaceChildren(...gardes.map((v) => {
        const [g, long] = loi.groupes[v[2]] || ["", ""];
        return h("tr", {},
          h("td", {}, survolPersonne(lien(`https://www.assemblee-nationale.fr/dyn/deputes/${v[0]}`, v[1]), v[0], v[1], g ? avecLogo("groupe", g, long) : null)),
          h("td", {}, g ? survol(h("span", { class: "nom" }, g), [long], logo(g)) : ""),
          h("td", {}, etiquettePosition(v[3]), v[4] ? h("small", {}, " par délégation") : null),
          h("td", {}, ecart(v) ? "Autre que la majorité de son groupe" : ""));
      }));
      info.textContent = `${pluriel(gardes.length, "député")} sur ${nombre(votes.length)} dans ce scrutin.`;
    }
    for (const el of [nom, groupe, position, seuls]) el.addEventListener("input", remplir);
    const bloc = h("details", { class: "donnees" }, h("summary", {}, `Voir le vote de chaque député (${nombre(votes.length)})`),
      h("div", { class: "libre" },
        h("div", { class: "filtres" }, h("label", {}, "Nom", nom), h("label", {}, "Groupe", groupe), h("label", {}, "Position", position),
          h("label", { class: "case" }, seuls, "Seulement ceux qui n'ont pas voté comme la majorité de leur groupe")),
        info, h("div", { class: "defile" }, h("table", { class: "brut deputes" },
          h("thead", {}, h("tr", {}, ["Député", "Groupe", "Vote", ""].map((t) => h("th", { scope: "col" }, t)))), corps))));
    bloc.addEventListener("toggle", () => { if (bloc.open && !corps.children.length) remplir(); });
    return bloc;
  }

  const urlScrutin = (sc) => (sc[0].startsWith("VTANR") ? `https://www.assemblee-nationale.fr/dyn/${sc[2]}/scrutins/${sc[1]}` : null);
  function blocVote(loi, sc) {
    const [, , , date, , titre, , votants, p, c, a] = sc;
    const effectif = sc[11].reduce((t, g) => t + g[5], 0);
    return h("div", { class: "carte" },
      h("p", { class: "resultat" }, h("strong", {}, `${nombre(p)} pour, ${nombre(c)} contre`), `, ${pluriel(a, "abstention")}`),
      barre(p, a, c, p + a + c, phraseVotes(p, c, a)),
      h("p", { class: "aide" }, `Le ${dateLongue(date)}, ${effectif ? `${nombre(votants)} votants sur ${nombre(effectif)} députés (${pct(votants / effectif)})` : `${nombre(votants)} votants`}`,
        ". ", lien(urlScrutin(sc), "Page du scrutin"), hote(urlScrutin(sc)) ? "." : null),
      h("p", { class: "aide" }, `Vote sur ${titre}`),
      tableGroupes(loi, sc), sc[11].length ? legende(true) : null, tableDeputes(loi, sc));
  }

  function sectionVote(loi) {
    const ensembles = loi.scrutins.filter((x) => x[4] === "ensemble");
    const sec = h("section", { id: "vote" }, h("h2", {}, "Comment l'Assemblée a-t-elle voté ?"));
    if (loi.mode === "main_levee") {
      sec.append(h("p", { class: "lede" }, `Le ${dateLongue(loi.decision)}, l'Assemblée a adopté la version finale à main levée. Aucun décompte n'est conservé : on ne peut pas dire qui a voté pour ou contre.`));
    } else if (loi.mode === "article_49_3") {
      sec.append(h("p", { class: "lede" }, `Le texte a été considéré comme adopté sans vote le ${dateLongue(loi.decision)}, par l'article 49, alinéa 3 de la Constitution.`));
      const motions = loi.scrutins.filter((x) => x[4] === "motion_censure" && x[3] === loi.decision);
      if (motions.length) {
        const voix = motions.map((x) => nombre(x[8]));
        sec.append(h("p", { class: "lede" }, `${motions.length > 1 ? `${motions.length} motions de censure ont été rejetées` : "Une motion de censure a été rejetée"} ce jour-là : ${voix.length > 1 ? `${voix.slice(0, -1).join(", ")} et ${voix.at(-1)}` : voix[0]} voix pour.`));
      }
    }
    if (!ensembles.length) return sec;
    const boite = h("div", {});
    const choix = ensembles.length > 1 ? h("div", { class: "choix-vote", role: "group", "aria-label": "Vote affiché" }) : null;
    // the detail by group matters most: the vote of the Congress has none
    const defaut = ensembles.find((x) => x[0] === loi.final && x[11].length) || ensembles.find((x) => x[11].length) || ensembles[0];
    function afficher(sc) {
      boite.replaceChildren(blocVote(loi, sc));
      choix?.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.uid === sc[0]));
    }
    if (loi.mode !== "scrutin") sec.append(h("p", { class: "lede" }, `${ensembles.length > 1 ? "Les scrutins publics ci-dessous portent" : "Le scrutin public ci-dessous porte"} sur une version antérieure du texte.`));
    if (choix) {
      choix.append(...ensembles.map((sc) => h("button", { type: "button", class: "bouton", "data-uid": sc[0], onclick: () => afficher(sc) },
        `${dateLongue(sc[3])}${sc[0] === loi.final ? " (vote final)" : ""}`)));
      sec.append(h("p", { class: "lede" }, "Un texte peut être voté plusieurs fois, à chaque lecture. Choisir le vote à afficher."), choix);
    }
    sec.append(boite);
    afficher(defaut);
    return sec;
  }

  function sectionScrutins(loi) {
    if (!loi.scrutins.length) return null;
    const presents = [...new Set(loi.scrutins.map((x) => x[4]))].sort((a, b) => Object.keys(TYPES).indexOf(a) - Object.keys(TYPES).indexOf(b));
    const type = h("select", {}, h("option", { value: "" }, "Tous"), presents.map((t) => h("option", { value: t }, TYPES[t] || t)));
    const issue = h("select", {}, h("option", { value: "" }, "Tous"), h("option", { value: "adopté" }, "Adoptés"), h("option", { value: "rejeté" }, "Rejetés"));
    const mots = h("input", { type: "search", autocomplete: "off", placeholder: "Auteur, article, mot du titre" });
    const liste = h("div", { class: "scrutins carte" });
    const info = h("p", { class: "aide", role: "status" });
    const plus = h("button", { type: "button", class: "bouton" }, "Afficher plus de votes");
    let limite = VOTES_PAR_PAGE;
    function remplir() {
      const q = sansAccent(mots.value);
      const gardes = loi.scrutins.filter((x) => (!type.value || x[4] === type.value) && (!issue.value || x[6] === issue.value) && (!q || sansAccent(x[5]).includes(q)));
      info.textContent = `${pluriel(gardes.length, "vote")}${gardes.length < loi.scrutins.length ? ` sur ${nombre(loi.scrutins.length)}` : ""}.`;
      liste.replaceChildren(...gardes.slice(0, limite).map((sc) => {
        const d = h("details", {}, h("summary", {}, h("span", { class: "sc-titre" }, h("small", {}, `${dateCourte(sc[3])} ${sc[3].slice(0, 4)}, ${TYPES[sc[4]] || sc[4]}`), majuscule(sc[5])),
          h("span", { class: "sc-issue" }, h("b", {}, sc[6] === "adopté" ? "Adopté" : "Rejeté"), h("small", {}, sc[4] === "motion_censure" ? `${nombre(sc[8])} pour` : `${nombre(sc[8])} pour, ${nombre(sc[9])} contre`))));
        d.addEventListener("toggle", () => { if (d.open && d.children.length === 1) d.append(h("div", {}, tableGroupes(loi, sc), sc[11].length && sc[4] !== "motion_censure" ? legende(true) : null, h("p", { class: "aide" }, lien(urlScrutin(sc), "Page du scrutin sur le site de l'Assemblée")))); });
        return d;
      }));
      liste.hidden = !gardes.length;
      plus.hidden = gardes.length <= limite;
    }
    plus.addEventListener("click", () => { limite += VOTES_PAR_PAGE; remplir(); });
    for (const el of [type, issue, mots]) el.addEventListener("input", () => { limite = VOTES_PAR_PAGE; remplir(); });
    remplir();
    return h("section", { id: "scrutins" }, h("h2", {}, "Tous les scrutins publics sur ce texte"),
      h("p", { class: "lede" }, "Amendements, articles, motions. Ouvrir un vote pour voir la position des groupes. Les votes à main levée, plus nombreux, ne sont pas enregistrés."),
      h("div", { class: "filtres" }, h("label", {}, "Type", type), h("label", {}, "Résultat", issue), h("label", {}, "Chercher", mots)), info, liste, plus);
  }

  function duree(a, b) {
    const jours = Math.round((jour(b) - jour(a)) / 864e5);
    if (jours < 60) return pluriel(jours, "jour");
    const mois = Math.round(jours / 30.44);
    return mois < 24 ? `${mois} mois` : `${nf.format(Math.round(mois / 6) / 2)} ans`;
  }

  // The statement of the authors: folded under a line when a summary already says what the
  // law does, open otherwise
  function sectionMotifs(loi, replie) {
    const dossier = lien(loi.urls.an, "dossier de l'Assemblée");
    if (!loi.expose.length && replie) return null;
    const titre = h("h2", {}, "Pourquoi cette loi, selon ses auteurs");
    if (!loi.expose.length) return h("section", { id: "motifs" }, titre, h("p", { class: "lede" }, "L'exposé des motifs n'est pas dans les données ouvertes de Légifrance pour cette loi. Il se lit dans le ", dossier, "."));
    const expose = [h("blockquote", { class: "expose carte" }, loi.expose.map((p) => h("p", {}, p))),
      loi.expose_coupe ? h("p", { class: "aide" }, "La suite se lit dans le ", dossier, ".") : null];
    return h("section", { id: "motifs" }, titre,
      h("p", { class: "lede" }, `Début de l'exposé des motifs, écrit par ${loi.origine === "projet" ? "le Gouvernement" : "les auteurs de la proposition"} pour défendre le texte déposé. La loi votée peut en différer.`),
      replie ? h("details", { class: "donnees" }, h("summary", {}, "Lire l'exposé des motifs"), h("div", { class: "libre" }, expose)) : expose);
  }

  function dessinerLoi(loi) {
    document.title = `${loi.titre} : Paroles & Actes`;
    const auteurs = loi.auteurs.map(([ref, nom, g, chambre]) => [survolPersonne(h("span", { class: "nom", tabindex: "0" }, nom), ref, nom,
      g ? avecLogo(chambre === "Sénat" ? "parti" : "groupe", g, chambre === "Sénat" ? `${g}, Sénat` : g) : null), g ? ` (${chambre === "Sénat" ? `${g}, Sénat` : g})` : ""]);
    // "A, B et C", or "A, B et 4 autres"
    const cites = auteurs.length > 3 ? [...auteurs.slice(0, 2), `${auteurs.length - 2} autres`] : auteurs;
    const signataires = cites.flatMap((a, i) => [i ? (i === cites.length - 1 ? " et " : ", ") : "", a].flat());
    const origine = loi.origine === "projet" ? ["Projet de loi du Gouvernement"] : auteurs.length ? ["Proposition de loi de ", ...signataires] : ["Proposition de loi de parlementaires"];
    const final = loi.scrutins.find((x) => x[0] === loi.final);
    const adoption = loi.mode === "scrutin" && final
      ? `adoptée par ${nomChambre[loi.chambre_decision] || "l'Assemblée"} le ${dateLongue(loi.decision)} : ${phraseVotes(final[8], final[9], final[10])}`
      : loi.mode === "main_levee" ? `adoptée par l'Assemblée à main levée le ${dateLongue(loi.decision)}`
        : `considérée comme adoptée sans vote par l'Assemblée le ${dateLongue(loi.decision)} (article 49.3)`;
    const u = loi.urls;
    const faits = [`Loi n° ${loi.numero} du ${dateLongue(loi.date)}. `, ...origine, `, ${adoption}.`];
    const resume = loi.resume && { texte: loi.resume[0], url: loi.resume[1], date: loi.resume[2], avant: loi.resume[3] };
    $("vue-loi").replaceChildren(
      h("div", { class: "tete cartel" }, h("p", { class: "retour" }, h("a", { href: "#" }, "Toutes les lois")), h("h1", {}, loi.titre), h("span", { class: "badge" }, "expérimental"),
        resume
          ? [h("p", { class: "chapo" }, resume.texte),
            h("p", { class: "source" }, `Résumé de vie-publique.fr${resume.date ? `, ${dateLongue(resume.date)}` : ""}${resume.avant ? ", écrit avant la promulgation" : ""}. `, lien(resume.url, "Lire leur explication complète")),
            h("p", { class: "faits" }, faits)]
          : h("p", { class: "chapo" }, faits),
        h("p", { class: "liens" }, [["Texte de la loi (Légifrance)", u.legifrance], ["Dossier de l'Assemblée", u.an], ["Dossier du Sénat", u.senat], ["Explication de vie-publique.fr", resume ? null : u.vie_publique]]
          .filter(([, url]) => hote(url)).map(([t, url]) => lien(url, t))),
        ...loi.evenements.map(([nom, , themes]) => h("p", { class: "aide" }, `Dans la chronologie du site : ${nom}. `,
          h("a", { href: `index.html#theme=${encodeURIComponent(themes[0])}` }, "Voir le thème"), "."))),
      sectionVote(loi),
      h("section", { id: "parcours" }, h("h2", {}, "Par où est-elle passée ?"),
        h("p", { class: "lede" }, loi.depot ? `${majuscule(duree(loi.depot, loi.date))} entre le dépôt et la promulgation.` : ""),
        h("ol", { class: "parcours carte" }, loi.etapes.map((e) => {
          const [quoi, detail] = phraseEtape(e, loi);
          return h("li", {}, h("time", { datetime: e[0] }, dateLongue(e[0])), h("div", {}, h("strong", {}, quoi), detail ? h("span", {}, detail) : null));
        }))),
      sectionMotifs(loi, Boolean(resume)) || "",
      sectionScrutins(loi) || "",
    );
  }

  // ---------- navigation ----------
  const numeroDemande = () => new URLSearchParams(location.hash.slice(1)).get("loi");
  // the painting is only a thin band above a law
  const reduireBandeau = (oui) => document.body.classList.toggle("une-loi", Boolean(oui));
  reduireBandeau(numeroDemande()); // before the data come, so that the page does not jump
  function naviguer() {
    cacher();
    const numero = numeroDemande();
    const connue = numero && ix.lois.some((l) => l[0] === numero);
    $("vue-liste").hidden = Boolean(connue);
    $("vue-loi").hidden = !connue;
    reduireBandeau(connue);
    if (!connue) {
      document.title = "Lois : Paroles & Actes";
      dessinerVueListe();
      return;
    }
    scrollTo(0, 0);
    if (cache[numero]) return dessinerLoi(cache[numero]);
    $("vue-loi").replaceChildren(h("p", { class: "lede" }, "Chargement…"));
    const sc = h("script", { src: `donnees/lois/${encodeURIComponent(numero)}.js` });
    sc.onerror = () => $("vue-loi").replaceChildren(h("p", { class: "lede" }, "Les données de cette loi sont introuvables. Relancer « make site »."));
    document.head.append(sc);
  }

  window.PA = {
    images: Bulle.charger,
    lois(d) {
      ix = d;
      const n = (f) => ix.lois.filter(f).length;
      $("chapo-liste").textContent = `${nombre(ix.lois.length)} lois promulguées depuis juillet 2022, et ce que l'Assemblée en a voté : `
        + `${n((l) => l[5] === "scrutin")} par scrutin public, ${n((l) => l[5] === "main_levee")} à main levée, ${n((l) => l[5] === "article_49_3")} sans vote, par l'article 49.3.`;
      $("pied").textContent = `Page générée le ${dateLongue(ix.genere)}, scrutins jusqu'au ${dateLongue(ix.dernier_scrutin)}. Sources : Assemblée nationale (open data, Licence Ouverte), DILA (Journal officiel, dossiers législatifs de Légifrance et résumés de vie-publique.fr, Licence Ouverte 2.0). Méthode : docs/methodologie/lois.md.`;
      naviguer();
    },
    loi(d) {
      cache[d.numero] = d;
      if (numeroDemande() === d.numero) dessinerLoi(d);
    },
  };

  // the search box stands in the header card, outside the form it belongs to
  $("filtres").addEventListener("submit", (e) => { e.preventDefault(); $("vue-lois").scrollIntoView({ behavior: defilement() }); });
  $("recherche-loi").addEventListener("input", () => { montrees = PAR_PAGE; dessinerVueListe(); });
  $("filtres").addEventListener("input", () => { montrees = PAR_PAGE; dessinerListe(); });
  $("plus").addEventListener("click", () => { montrees += PAR_PAGE; dessinerListe(); });
  addEventListener("hashchange", () => ix && naviguer());
  let attente = null;
  let largeur = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === largeur) return;
    largeur = innerWidth;
    clearTimeout(attente);
    attente = setTimeout(() => ix && !$("vue-liste").hidden && dessinerVueListe(), 150);
  });
})();
