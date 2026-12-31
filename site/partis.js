// "Partis" tab: the parties that have a group at the Assemblée, and one party at a time
// (#parti=ps&theme=retraites&periode=17). The page itself is drawn by fiche.js, as for a
// deputy; here is what is proper to a party. A party is its group: its position on a vote is
// that of the majority of the voters of the group. Data: donnees/partis/*.js, written by
// analysis/construire_partis.py, which gives the order of the fields of each row.
// All texts go through text nodes (titles and quotes are third-party data).
"use strict";

(() => {
  const { h, lien, nombre, pct, moisLong, pluriel, sansAccent, etiquettePosition, barre, phraseVotes, legende } = Outils; // outils.js
  const { vignette } = Bulle; // bulle.js
  const N_ORATEURS = 8;
  const $ = (id) => document.getElementById(id);

  let partis = [];
  const noms = new Map(); // every name of a party, in lower case -> the party
  const lireParti = ([id, nom, famille, deputes, depuis2022, president, groupes]) => ({
    id, nom, famille, deputes, depuis2022, president,
    groupes: groupes.map(([sigle, complet, debut, fin, ref]) => ({ sigle, complet, debut, fin, ref })),
  });

  const F = Fiche({
    cle: "parti", dossier: "partis", titre: "Partis",
    mots: {
      fonctions: "Groupe", sesParoles: "de ses prises de parole",
      fonce: "position explicite, motion votée ou texte signé par la moitié du groupe", clair: "autre prise de parole ou texte de quelques députés",
      ecart: "groupe partagé", colonnes: ["Propositions", "dont signées par la moitié du groupe"],
      pasVote: "Moins de 3 votants", sansVote: (n) => `${pluriel(n, "texte")} mis au vote sans aucun votant du groupe`,
      pendant: "", pendantPeriode: " pendant cette période",
      ledeThemes: "Les thèmes dont le groupe parle le plus viennent d'abord. Pour chacun : la place du thème dans ses prises de parole, son dernier vote sur chaque texte, ses propositions et une phrase, de préférence dite au nom du groupe. Cliquer sur un thème limite toute la page à ce thème.",
    },
    // a group of the past ("SOC-A") or a family ("PS") leads to the party too
    trouver: (nom) => noms.get(sansAccent(nom || ""))?.id || null,
    nom: (id) => partiDe(id).nom,
    // the rows of donnees/partis/<id>.js
    vote: (d, i) => ({ p: d.votes[i], compte: d.decomptes[i], ecart: (d.divises ??= new Set(d.partages)).has(i) }),
    signature: ([, fort, qui, auteurs, n, effectif]) => ({ fort, qui, auteurs, n, effectif }),
    phrase: ([date, doc, type, texte, qui, auNom, themes]) => ({ date, doc, type, texte, qui, auNom, themes }),
    passage: ([theme, mois, qui, n]) => ({ theme, mois, qui, n }),
    aVote: (v) => votants(v) > 0,
    dessinerListe, enTete, bilan, positionVote, sommeVotes, phraseSignatures, sections,
    parQui: (sel) => ` par ${pluriel(new Set(sel.passages.map((x) => x.qui)).size, "député")}`,
    parole: (x) => [lienElu(x.qui), ", "],
    carteParoles: (sel) => (sel.passages.length ? h("p", { class: "aide" }, "Surtout ", enumerer(orateurs(sel).slice(0, 3).map(([qui]) => lienElu(qui)))) : null),
    plusParoles: (sel) => (sel.passages.length ? h("p", {}, "En parlent le plus : ", enumerer(orateurs(sel).slice(0, 5).map(([qui, n]) => [lienElu(qui), ` (${nombre(n)})`]))) : null),
    carteVotes: (votes) => { const n = votes.filter((v) => v.ecart).length; return n ? h("p", {}, `Groupe partagé sur ${pluriel(n, "texte")}`) : null; },
    plusVotes: (votes) => { const l = votes.filter((v) => v.ecart); return l.length ? h("p", {}, `Groupe partagé (${l.length}) : `, F.listeTitres(l)) : null; },
    infoSignatures: (l) => `${pluriel(l.length, "proposition")}, dont ${l.filter((t) => t.fort).length} signée${l.filter((t) => t.fort).length > 1 ? "s" : ""} par la moitié du groupe`,
    auteurs: (t) => (t.qui === null ? ", texte d'un autre groupe" : [", par ", lienElu(t.qui), t.auteurs > 1 ? ` et ${pluriel(t.auteurs - 1, "autre")}` : ""]),
    roleSignature: (t) => `Signée par ${nombre(t.n)} de ses ${nombre(t.effectif)} députés`,
    mentionSignature: (t) => `signée par ${nombre(t.n)} de ses ${nombre(t.effectif)} députés`,
    choixPhrases: (l) => [["Au nom du groupe", l.filter((x) => x.auNom)]],
    choixVotes: (votes, censures) => [["Toutes ses positions", votes.filter((v) => v.p !== "-")], ["Pour", votes.filter((v) => v.p === "p")],
      ["Contre", votes.filter((v) => v.p === "c")], ["Abstention", votes.filter((v) => v.p === "a")], ["Groupe partagé", votes.filter((v) => v.ecart)],
      ["Motions de censure", censures], ["Moins de 3 votants", votes.filter((v) => v.p === "-")]],
    choixSignatures: (l) => [["Signées par la moitié du groupe", l.filter((t) => t.fort && t.qui !== null)], ["De quelques députés", l.filter((t) => !t.fort)],
      ["D'autres groupes, signées par la moitié du groupe", l.filter((t) => t.qui === null)]],
  }); // fiche.js

  const votants = (v) => v.compte[0] + v.compte[1] + v.compte[2];
  const partiDe = (id) => partis.find((p) => p.id === id);
  const enumerer = (liste) => liste.flatMap((x, i) => [i ? (i === liste.length - 1 ? " et " : ", ") : "", x]);
  // the page of a deputy, on the same theme and period
  function adresseElu(p) {
    const q = new URLSearchParams({ elu: p.id });
    if (F.etat.theme) q.set("theme", F.etat.theme);
    if (F.etat.periode) q.set("periode", F.etat.periode);
    return `elus.html#${q}`;
  }
  const lienElu = (rang) => h("a", { href: adresseElu(F.ix.elus[rang]) }, F.ix.elus[rang].nomComplet);
  // speakers, those who spoke most first: [rank, speeches]
  function orateurs(sel) {
    const n = new Map();
    for (const x of sel.passages) n.set(x.qui, (n.get(x.qui) || 0) + x.n);
    return [...n].sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  }

  // ---------- list of the parties ----------
  function dessinerListe() {
    $("liste").replaceChildren(h("ul", { class: "elus partis" }, partis.map((p) => h("li", {}, h("a", { href: F.adresse(p.id), class: "elu" },
      vignette("parti", p.famille, p.famille, "moyenne"),
      h("span", {}, h("b", {}, p.nom), h("small", {}, `Groupe ${p.groupes.at(-1).complet}`), h("small", {}, pluriel(p.deputes, "député"))))))));
  }

  // ---------- header ----------
  function enTete(d) {
    const p = partiDe(d.id);
    const groupe = p.groupes.at(-1);
    const suite = p.groupes.map((g) => g.sigle).filter((g, i, l) => g !== l[i - 1]);
    const declares = d.declares.map(([nom, n]) => `${nom} (${nombre(n)})`).join(", ");
    const date = d.declares.map((x) => x[2]).filter(Boolean).sort().at(-1);
    return h("header", { class: "tete tete-elu" }, vignette("parti", p.famille, p.famille, "grande"),
      h("div", {}, h("p", { class: "retour" }, h("a", { href: "#" }, "Tous les partis")),
        h("h1", {}, p.nom), " ", h("span", { class: "badge" }, "expérimental"),
        h("p", { class: "groupe-elu" }, h("span", {}, `Groupe ${groupe.complet}`), h("span", {}, `${pluriel(p.deputes, "député")} aujourd'hui, ${nombre(p.depuis2022)} depuis 2022`)),
        h("p", { class: "faits" }, "Groupe présidé par ", lienElu(p.president), ".", suite.length > 1 ? ` Sigles du groupe depuis 2022 : ${suite.join(", puis ")}.` : ""),
        h("p", { class: "faits" }, `Parti déclaré par ces députés${date ? ` (${moisLong(date)})` : ""} : ${declares}.`),
        h("p", { class: "liens" }, lien(`https://www.assemblee-nationale.fr/dyn/org/${groupe.ref}`, "Page du groupe à l'Assemblée nationale"))));
  }

  // ---------- votes and texts ----------
  function positionVote(v, censure) {
    const [pour, contre, abst, membres] = v.compte;
    if (censure) {
      return [h("span", { class: `position pos-${v.p === "p" ? "m" : "v"}` }, v.p === "p" ? "Votée" : pour ? "Votée par une minorité" : "Pas votée"),
        h("small", {}, `${nombre(pour)} voix pour ${pluriel(membres, "député")}`)];
    }
    const detail = phraseVotes(pour, contre, abst);
    return [v.p === "-" ? h("span", { class: "position pos-v" }, "Moins de 3 votants") : etiquettePosition(v.p === "x" ? null : v.p),
      barre(pour, abst, contre, membres, `${detail}, sur ${pluriel(membres, "député")} du groupe`), h("small", {}, detail),
      h("small", {}, `${pluriel(votants(v), "votant")} sur ${nombre(membres)}`, v.ecart ? [", ", h("b", {}, "groupe partagé")] : null)];
  }
  // The voices of its deputies on several texts, added up: a deputy counts once per text
  function sommeVotes(votes) {
    if (votes.length < 2) return null; // the only text says it all
    const [pour, contre, abst, membres] = [0, 1, 2, 3].map((k) => F.somme(votes, (v) => v.compte[k]));
    const detail = phraseVotes(pour, contre, abst);
    return h("div", { class: "somme" }, h("p", {}, "Voix de ses députés, additionnées sur ces ", nombre(votes.length), " textes : ", h("b", {}, detail), "."),
      barre(pour, abst, contre, membres, detail), legende(true));
  }
  // "408 propositions de ses députés, dont 313 signées par la moitié du groupe au moins"
  function phraseSignatures(signatures) {
    const siennes = signatures.filter((t) => t.qui !== null);
    const fortes = siennes.filter((t) => t.fort).length;
    const autres = signatures.length - siennes.length;
    const combien = fortes === siennes.length ? (fortes > 1 ? "toutes signées" : "signée") : `dont ${fortes || "aucune"} signée${fortes > 1 ? "s" : ""}`;
    return [siennes.length ? `${pluriel(siennes.length, "proposition")} de ses députés, ${combien} par la moitié du groupe au moins` : null,
      autres ? `${pluriel(autres, "proposition")} d'autres groupes signée${autres > 1 ? "s" : ""} par la moitié du groupe au moins` : null].filter(Boolean).join(", et ");
  }

  // ---------- in a few sentences ----------
  function bilan(d, sel) {
    const n = F.compter(sel.votes);
    const total = sel.votes.length;
    const moyenne = (f) => pct(F.somme(sel.votes, f) / Math.max(1, total));
    const divises = sel.votes.filter((v) => v.ecart).length;
    const sans = sel.votes.filter((v) => v.p === "-").length;
    const positions = [[n.p, "pour"], [n.c, "contre"], [n.a, "abstention"], [sans, "moins de 3 votants"]].filter(([k]) => k).map(([k, nom]) => `${nom} ${nombre(k)} fois`);
    const votes = total
      ? [`Position de sa majorité sur ${pluriel(total, "scrutin")} : ${positions.join(", ")}`, `Groupe ${divises ? `partagé ${nombre(divises)} fois` : "jamais partagé"}`,
        `En moyenne, ${moyenne((v) => votants(v) / v.compte[3])} de ses députés ont pris part à ces votes (ensemble de l'Assemblée : ${moyenne((v) => (v.pour + v.contre + v.abst) / 577)})`]
      : ["Aucun scrutin pendant cette période"];
    return `${[F.phrasePassages(sel), ...votes, sel.signatures.length ? phraseSignatures(sel.signatures) : "Aucune proposition"].join(". ")}.`;
  }

  // ---------- its deputies ----------
  function sections(d, sel, theme) {
    const sigles = partiDe(d.id).groupes.filter((g) => !g.fin).map((g) => g.sigle);
    const actuels = F.ix.elus.filter((p) => p.enFonction && sigles.includes(p.groupe));
    const grille = (elus) => h("ul", { class: "elus" }, elus.map(([p, note]) => F.carteElu(p, note, adresseElu(p))));
    const premiers = orateurs(sel).slice(0, N_ORATEURS).map(([qui, n]) => [F.ix.elus[qui], `${pluriel(n, "prise")} de parole`]);
    return h("section", { id: "deputes" }, h("h2", {}, theme ? "Ses députés qui parlent le plus de ce thème" : "Ses députés qui parlent le plus en séance"),
      h("p", { class: "lede" }, "Cliquer sur un député pour voir ses propres votes, phrases et propositions."),
      premiers.length ? grille(premiers) : h("p", { class: "aide" }, "Aucune prise de parole pendant cette période."),
      actuels.length ? h("details", { class: "donnees" }, h("summary", {}, `Les ${actuels.length} députés du groupe aujourd'hui`), h("div", { class: "libre" }, grille(actuels.map((p) => [p, null])))) : null);
  }

  // ---------- data ----------
  window.PA = {
    images: Bulle.charger,
    elus: F.indexer,
    partis(d) {
      partis = d.partis.map(lireParti);
      for (const p of partis) for (const nom of [p.id, p.nom, p.famille, ...p.groupes.map((g) => g.sigle)]) noms.set(sansAccent(nom), p);
      F.demarrer();
    },
    elusCommun: F.commun,
    parti: F.recevoir,
  };
})();
