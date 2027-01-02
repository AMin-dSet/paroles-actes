// A thread: one subject followed from law to law (donnees/fils.js, written by
// analysis/construire_fils.py). Two drawings: the steps before and after an event of the
// chronology ("Thèmes" page), and what each text changed ("Lois" page).
// Its texts are written by an AI from the pages they cite: every block says so.
"use strict";

const Fil = (() => {
  const { h, lien, dateLongue, moisLong, pluriel, barre, phraseVotes } = Outils; // outils.js
  const NATURES = {
    loi: "Loi", decret: "Décret", justice: "Justice", parlement: "Assemblée nationale",
    gouvernement: "Gouvernement", decision_locale: "Préfecture", mobilisation: "Manifestation",
  };
  let fils = [];

  const mention = (fil) => h("p", { class: "aide mention-ia" }, `Textes rédigés le ${dateLongue(fil.le)} par ${fil.par}, à partir des sources citées. `,
    fil.relu ? "Relus par une personne." : "Pas encore relus par une personne : en cas de doute, la source fait foi.");
  const source = (url, nom, avant = "Source : ") => h("small", { class: "ref" }, avant, lien(url, nom));
  const adresseLoi = (numero, voir) => `lois.html#loi=${encodeURIComponent(numero)}${voir ? "&voir=sujet" : ""}`;

  function etape(e, ici, liee) {
    const vote = e.pour !== undefined && h("div", { class: "vote-etape" },
      barre(e.pour, e.abst, e.contre, e.pour + e.abst + e.contre, phraseVotes(e.pour, e.contre, e.abst)),
      h("small", {}, `${e.objet}${e.vote === e.date ? "" : `, ${dateLongue(e.vote)}`} : ${phraseVotes(e.pour, e.contre, e.abst)}`));
    return h("li", { class: ici && "ici" }, h("time", { datetime: e.date }, dateLongue(e.date), h("small", {}, NATURES[e.nature])),
      h("div", {}, h("strong", {}, e.titre), h("span", {}, e.resume), vote,
        h("p", { class: "ref" }, "Source : ", lien(e.url, e.source), e.url2 ? [", ", lien(e.url2, e.source2)] : null,
          liee && e.loi ? [". ", h("a", { href: adresseLoi(e.loi) }, "Page de cette loi")] : null)));
  }
  // ici: the step to set apart; numero: the law whose page this is, not linked to itself
  const liste = (etapes, ici, numero) => h("ol", { class: "parcours carte etapes-fil" }, etapes.map((e) => etape(e, e === ici, e.loi !== numero)));

  // Under an event: how it ended and what came after, what came before. null when no thread
  // follows it.
  function evenement(id) {
    const fil = fils.find((f) => f.etapes.some((e) => e.evenement === id));
    if (!fil) return null;
    const rang = fil.etapes.findIndex((e) => e.evenement === id);
    const derniereLoi = fil.etapes.findLast((e) => e.loi)?.loi;
    const volet = (titre, etapes, n, detail) => {
      if (!n) return null;
      const d = h("details", {}, h("summary", {}, h("b", {}, titre), ` ${pluriel(n, "étape")}, ${detail}`));
      // drawn when opened; the opened event takes the whole width, and must not run away
      // from under the pointer
      let haut = null;
      d.firstChild.addEventListener("click", () => { haut = d.firstChild.getBoundingClientRect().top; });
      d.addEventListener("toggle", () => {
        if (d.open && d.children.length === 1) {
          d.append(h("div", {}, liste(etapes, fil.etapes[rang]),
            derniereLoi ? h("p", {}, h("a", { href: adresseLoi(derniereLoi, true) }, "Ce que chaque loi a changé, règle par règle")) : null, mention(fil)));
        }
        if (haut !== null) scrollBy({ top: d.firstChild.getBoundingClientRect().top - haut, behavior: "instant" });
        haut = null;
      });
      return d;
    };
    const apres = fil.etapes.slice(rang + 1);
    const avant = fil.etapes.slice(0, rang);
    return h("div", { class: "fil-evenement" },
      volet("Et ensuite ?", fil.etapes.slice(rang), apres.length, `jusqu'au ${dateLongue(apres.at(-1)?.date || fil.le)}`),
      volet("Et avant ?", avant, avant.length, `depuis ${avant[0]?.date.slice(0, 4)}`));
  }

  const deLaLoi = (numero) => fils.find((f) => f.etapes.some((e) => e.loi === numero));

  // On the page of a law: the rules followed, before and today, whichever text changed them
  function loi(numero) {
    const fil = deLaLoi(numero);
    if (!fil) return null;
    const ici = fil.etapes.find((e) => e.loi === numero);
    const suivantes = fil.etapes.filter((e) => e.loi && e.date > ici.date);
    // laws older than the site's list: the rules the thread starts from
    const depart = fil.etapes.filter((e) => e.nature === "loi" && !e.loi && e.date < fil.avant);
    const siens = fil.changements.filter((c) => c.loi === numero).length;
    const case_ = (nom, ...contenu) => h("td", { "data-nom": nom }, ...contenu);
    return h("section", { id: "sujet" },
      h("h2", {}, `Sur le même sujet : ${fil.titre.charAt(0).toLowerCase()}${fil.titre.slice(1)}`),
      h("p", { class: "lede" }, fil.chapo), mention(fil),
      depart.length ? [h("h3", {}, depart.length > 1 ? "Les lois de départ" : "La loi de départ"), liste(depart)] : null,
      h("h3", {}, suivantes.length ? "Ce qui a changé, loi après loi" : "Ce qui a changé au total"),
      h("p", { class: "aide" }, `${pluriel(fil.changements.length, "règle")} suivie${fil.changements.length > 1 ? "s" : ""}. Cette loi en a changé ${siens} (en bleu).`,
        suivantes.length ? [suivantes.length > 1 ? " Lois plus récentes sur ce sujet : " : " Loi plus récente sur ce sujet : ", suivantes.map((e, i) => [i ? ", " : "", h("a", { href: adresseLoi(e.loi, true) }, e.titre)]), "."] : null),
      h("table", { class: "changements" },
        h("thead", {}, h("tr", {}, [["Règle"], ["Avant", `en ${moisLong(fil.avant)}, ${fil.moment}`], ["Aujourd'hui", `au ${dateLongue(fil.le)}`], ["Changé par"]]
          .map(([t, detail]) => h("th", { scope: "col" }, t, detail ? h("small", {}, detail) : null)))),
        h("tbody", {}, fil.changements.map((c) => h("tr", { class: c.loi === numero && "ici" },
          h("th", { scope: "row" }, c.sujet),
          case_(`Avant (${moisLong(fil.avant)})`, c.avant, source(c.avant_url, c.avant_source)),
          case_("Aujourd'hui", c.apres, c.limite ? h("span", { class: "limite" }, c.limite, source(c.limite_url, c.limite_source)) : null),
          case_("Changé par", c.acte
            ? [c.loi === numero ? h("b", {}, "Cette loi") : c.loi ? h("a", { href: adresseLoi(c.loi, true) }, c.acte.split(",")[0]) : c.acte.split(",")[0],
              c.acte.includes(",") ? `, ${c.acte.split(", ")[1]}` : null, h("small", {}, dateLongue(c.date)), source(c.url, "texte", "")]
            : ["Rien n'a changé", source(c.url, c.source)]))))),
      h("p", { class: "aide" }, fil.limites),
      h("details", { class: "donnees" }, h("summary", {}, `Toutes les étapes, de ${fil.etapes[0].date.slice(0, 4)} à ${fil.etapes.at(-1).date.slice(0, 4)} : lois, procès, décisions (${fil.etapes.length})`),
        h("div", { class: "libre" }, liste(fil.etapes, ici, numero))),
      fil.mots.length ? h("dl", { class: "mots-fil" }, fil.mots.map((m) => h("div", {}, h("dt", {}, m.mot), h("dd", {}, m.definition, source(m.url, m.source))))) : null);
  }

  return { charger(d) { fils = d; }, evenement, loi, titre: (numero) => deLaLoi(numero)?.titre, adresseLoi };
})();
