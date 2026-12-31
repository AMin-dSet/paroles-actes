// "Élus" tab: the list of the deputies, and one deputy at a time
// (#elu=PA720614&theme=retraites&periode=17). The page itself is drawn by fiche.js; here is
// what is proper to a deputy. Data: donnees/elus/*.js, written by analysis/construire_elus.py,
// which gives the order of the fields of each row.
// All texts go through text nodes (titles and quotes are third-party data).
"use strict";

(() => {
  const { h, lien, nombre, pct, dateLongue, moisLong, pluriel, sansAccent, POSITIONS, etiquettePosition } = Outils; // outils.js
  const { vignette } = Bulle; // bulle.js
  const $ = (id) => document.getElementById(id);

  // "ecart": otherwise than the majority of the group; on a motion of censure ("s": the group
  // did not vote for it), only a vote for it can differ
  const enEcart = (p, g) => ("pca".includes(p) && "pca".includes(g) && p !== g) || (p === "p" && g === "s");
  const F = Fiche({
    cle: "elu", dossier: "elus", titre: "Élus",
    mots: {
      fonctions: "Groupe et fonctions", sesParoles: "de ses prises de parole de député",
      fonce: "position explicite, motion votée ou premier signataire", clair: "autre prise de parole ou cosignature",
      ecart: "différent de la majorité de son groupe", colonnes: ["Propositions signées", "dont premier signataire"],
      pasVote: "N'a pas voté", sansVote: (n) => `${pluriel(n, "scrutin")} sans vote de sa part`,
      pendant: " pendant son mandat", pendantPeriode: " pendant son mandat et cette période",
      ledeThemes: "Les thèmes dont l'élu parle le plus viennent d'abord. Pour chacun : la place du thème dans ses prises de parole, son dernier vote sur chaque texte, ses propositions et la phrase récente la plus explicite. Cliquer sur un thème limite toute la page à ce thème.",
    },
    trouver: (id) => (F.ix.parId[id] ? id : null),
    nom: (id) => F.ix.parId[id].nomComplet,
    // the rows of donnees/elus/<PA...>.js
    vote: (d, i) => ({ p: d.votes[i], g: d.votes_groupe[i], ecart: enEcart(d.votes[i], d.votes_groupe[i]) }),
    signature: ([, auteur]) => ({ auteur, fort: auteur }),
    phrase: ([date, doc, type, texte, gouv, themes]) => ({ date, doc, type, texte, gouv, themes }),
    passage: ([theme, mois, gouv, n]) => ({ theme, mois, gouv, n }),
    aVote: (v) => v.p !== "-",
    dessinerListe, enTete, bilan, positionVote, phraseSignatures,
    infoSignatures: (l) => `${pluriel(l.length, "proposition")} signée${l.length > 1 ? "s" : ""}, dont ${l.filter((t) => t.auteur).length} en premier signataire`,
    roleSignature: (t) => (t.auteur ? "Premier signataire" : "Cosignataire"),
    mentionSignature: (t) => (t.auteur ? "premier signataire" : "cosignée"),
    choixVotes: (votes, censures) => [["A pris part", votes.filter((v) => "pcan".includes(v.p))], ["Pour", votes.filter((v) => v.p === "p")],
      ["Contre", votes.filter((v) => v.p === "c")], ["Abstention", votes.filter((v) => v.p === "a")], ["Autrement que son groupe", votes.filter((v) => v.ecart)],
      ["Motions de censure", censures], ["N'a pas voté", votes.filter((v) => v.p === "-")]],
    choixSignatures: (l) => [["Premier signataire", l.filter((t) => t.auteur)], ["Cosignées", l.filter((t) => !t.auteur)]],
  }); // fiche.js
  const { nomGroupe, rangGroupe, groupeIllustre } = F;

  // ---------- list of the deputies ----------
  function dessinerListe() {
    const mots = sansAccent($("recherche-elu").value).split(/\s+/).filter(Boolean);
    const groupe = $("filtre-groupe").value;
    const mandat = $("filtre-mandat").value;
    const choisis = F.ix.elus.filter((p) => {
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
      h("ul", { class: "elus" }, elus.map((p) => F.carteElu(p))))));
  }

  // ---------- header ----------
  // Only the seats held since 2022 are known here: say so when there are several
  function phraseMandats(sieges) {
    const [debut, fin] = [sieges.at(-1)[3], sieges.at(-1)[4]];
    if (sieges.length === 1) return fin ? `Mandat du ${dateLongue(debut)} au ${dateLongue(fin)}` : `Siège depuis le ${dateLongue(debut)}`;
    return `Mandats depuis 2022 : ${sieges.map((f) => (f[4] ? `${moisLong(f[3])} à ${moisLong(f[4])}` : `depuis ${moisLong(f[3])}`)).join(", puis ")}`;
  }
  // the page of their party, on the same theme and period
  function adresseParti(groupe) {
    const q = new URLSearchParams({ parti: groupe });
    if (F.etat.theme) q.set("theme", F.etat.theme);
    if (F.etat.periode) q.set("periode", F.etat.periode);
    return `partis.html#${q}`;
  }
  function enTete(d) {
    const p = F.ix.parId[d.id];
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
        h("p", { class: "groupe-elu" }, p.groupe === "NI" ? h("span", {}, nomGroupe(p.groupe))
          : h("a", { class: "avec-logo", href: adresseParti(p.groupe) }, groupeIllustre(p.groupe)), h("span", {}, F.circonscription(p))),
        h("p", { class: "faits" }, `${faits.join(". ")}.`),
        h("p", { class: "liens" }, lien(`https://www.assemblee-nationale.fr/dyn/deputes/${p.id}`, "Fiche de l'Assemblée nationale"))));
  }

  // ---------- votes and texts ----------
  function positionVote(v, censure) {
    const position = censure ? h("span", { class: `position pos-${v.p === "p" ? "m" : "v"}` }, v.p === "p" ? "Votée" : "Pas votée")
      : v.p === "-" ? h("span", { class: "position pos-v" }, "N'a pas voté") : etiquettePosition(v.p);
    const groupe = v.ecart
      ? h("b", {}, censure ? "la majorité de son groupe ne l'a pas votée" : `son groupe : ${POSITIONS[v.g].toLowerCase()}`)
      : "pcas".includes(v.g) && "pca".includes(v.p) ? "comme son groupe" : null;
    return [position, groupe ? h("small", {}, groupe) : null];
  }
  // "2 propositions en premier signataire, 14 cosignées"
  function phraseSignatures(signatures) {
    const auteur = signatures.filter((t) => t.auteur).length;
    const autres = signatures.length - auteur;
    if (!auteur) return `${pluriel(autres, "proposition")} cosignée${autres > 1 ? "s" : ""}, aucune en premier signataire`;
    return `${pluriel(auteur, "proposition")} en premier signataire${autres ? `, ${nombre(autres)} cosignée${autres > 1 ? "s" : ""}` : ""}`;
  }

  // ---------- in one sentence ----------
  function bilan(d, sel) {
    const n = F.compter(sel.votes);
    const exprimes = n.p + n.c + n.a;
    const presence = F.somme(sel.votes, (v) => (v.pour + v.contre + v.abst) / 577) / Math.max(1, sel.votes.length);
    const avecGroupe = sel.votes.filter((v) => "pca".includes(v.p) && "pca".includes(v.g));
    const ecarts = avecGroupe.filter((v) => v.ecart).length;
    const morceaux = [F.phrasePassages(sel),
      sel.votes.length ? `${pluriel(exprimes, "vote")} sur ${pluriel(sel.votes.length, "scrutin")} (${pct(exprimes / sel.votes.length)} ; moyenne des députés aux mêmes scrutins : ${pct(presence)})` : "aucun scrutin pendant son mandat",
      sel.signatures.length ? phraseSignatures(sel.signatures) : "aucune proposition signée"];
    return `${morceaux.join("\u00a0; ")}.${avecGroupe.length ? ` ${ecarts ? `${nombre(ecarts)} ${ecarts > 1 ? "votes diffèrent" : "vote diffère"}` : "Aucun de ses votes ne diffère"} de la majorité de son groupe.` : ""}`;
  }

  // ---------- data ----------
  window.PA = {
    images: Bulle.charger,
    elus(d) {
      F.indexer(d);
      const groupes = Object.keys(d.groupes).sort((a, b) => rangGroupe(a) - rangGroupe(b) || a.localeCompare(b));
      $("filtre-groupe").append(...groupes.map((g) => h("option", { value: g }, g === "NI" ? "Non-inscrits (NI)" : `${nomGroupe(g)} (${g})`)));
      F.demarrer();
    },
    elusCommun: F.commun,
    elu: F.recevoir,
  };
  $("filtres").addEventListener("submit", (e) => e.preventDefault());
  $("filtres").addEventListener("input", dessinerListe);
})();
