// Author, licence and page of every picture of the site, as their licences ask. Data come
// from donnees/images.js, written by analysis/construire_images.py.
// All texts go through text nodes (names and credits are third-party data).
"use strict";

(() => {
  const nombre = (n) => new Intl.NumberFormat("fr-FR").format(n);
  const sansAccent = (t) => t.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();
  function lien(url, texte) {
    if (!/^https?:\/\//.test(url || "")) return texte;
    const a = document.createElement("a");
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.append(texte);
    return a;
  }
  function ligne([type, id]) {
    const x = Bulle.fiche(type, id);
    const li = document.createElement("li");
    const texte = document.createElement("div");
    const nom = document.createElement("strong");
    const details = document.createElement("small");
    nom.append(x.nom);
    details.append(x.legende ? `${x.legende}, ` : "", x.auteur, ", ", lien(x.url, x.licence), ", ", lien(x.page, "fichier d'origine"));
    texte.append(nom, details);
    li.append(Bulle.vignette(type, id, x.nom), texte);
    li.dataset.nom = sansAccent(x.nom);
    return li;
  }
  function remplir(section, cles) {
    cles.sort((a, b) => Bulle.fiche(...a).nom.localeCompare(Bulle.fiche(...b).nom, "fr"));
    document.querySelector(`#${section} .credits`).replaceChildren(...cles.map(ligne));
    document.getElementById(section).hidden = !cles.length;
  }

  window.PA = {
    images(d) {
      Bulle.charger(d);
      const cles = (type) => Object.keys(d[type]).map((id) => [type, id]);
      const portraits = cles("personne");
      const logos = [...cles("groupe"), ...cles("parti")];
      document.getElementById("chapo").textContent = `${nombre(portraits.length)} portraits et ${nombre(logos.length)} logos, tous sous licence libre, viennent de Wikimedia Commons. Ils sont réduits, et recadrés à l'affichage.`;
      remplir("logos", logos);
      remplir("portraits", portraits);
    },
  };
  document.getElementById("nom").addEventListener("input", (e) => {
    const cherche = sansAccent(e.target.value);
    for (const li of document.querySelectorAll("#portraits li")) li.hidden = !li.dataset.nom.includes(cherche);
  });
})();
