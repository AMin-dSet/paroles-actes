// The bubble shown next to the pointer, and the pictures it can hold: portraits of people,
// logos of groups and parties. Shared by the pages; the pictures come from
// donnees/images.js, written by analysis/construire_images.py, which gives the order of the
// fields. Without a free picture, the initials take its place.
// All texts go through text nodes (names and credits are third-party data).
"use strict";

const Bulle = (() => {
  const DOSSIER = "images/personnes-et-groupes/";
  const SIGLES = { "PCF et ultramarins (GDR)": "GDR", Gouvernement: "Gouv." };
  const boite = document.getElementById("bulle");
  let images = {};
  let courant = null; // element the bubble is about
  let tactile = false;
  let clavier = false; // last action made with the keyboard

  // ---------- pictures ----------
  const fiche = (type, id) => {
    const x = images[type]?.[id];
    return x ? { src: DOSSIER + x[0], nom: x[1], legende: x[2], auteur: x[3], licence: x[4], page: x[5], url: x[6] } : null;
  };
  function initiales(type, nom) {
    if (type !== "personne" && (SIGLES[nom] || nom.length < 7)) return SIGLES[nom] || nom.split("-")[0];
    const mots = nom.split(/[\s-]+/).filter((m) => /^\p{Lu}/u.test(m));
    return (type === "personne" && mots.length > 2 ? [mots[0], mots.at(-1)] : mots.slice(0, 3)).map((m) => m[0]).join("");
  }
  // The name is always written beside it: nothing to read aloud
  function vignette(type, id, nom, taille = "") {
    const el = document.createElement("span");
    const x = fiche(type, id);
    el.className = `vignette ${type === "personne" ? "portrait" : "logo"} ${taille}`;
    el.setAttribute("aria-hidden", "true");
    if (x) {
      const img = document.createElement("img");
      img.loading = "lazy";
      img.alt = "";
      img.src = x.src;
      el.append(img);
    } else {
      el.classList.add("sans-image");
      el.append(initiales(type, nom));
    }
    return el;
  }
  // "RN" preceded by its logo, when there is one
  function avecLogo(type, id, texte) {
    const el = document.createElement("span");
    el.className = "avec-logo";
    el.append(...(fiche(type, id) ? [vignette(type, id, texte, "mini")] : []), texte);
    return el;
  }
  function credit(x) {
    const quoi = x.legende ? x.legende[0].toUpperCase() + x.legende.slice(1) : "Photo";
    return `${quoi} : ${[x.auteur, x.licence].filter(Boolean).join(", ")}`;
  }

  // ---------- bubble ----------
  function remplir(lignes, visuel) {
    const texte = document.createElement("div");
    texte.append(...lignes.filter(Boolean).map((l, i) => {
      const el = document.createElement(i ? "p" : "b");
      el.append(l);
      return el;
    }));
    boite.replaceChildren(texte);
    boite.classList.toggle("illustree", Boolean(visuel));
    boite.classList.toggle("agrandie", visuel?.taille === "zoom");
    if (visuel) {
      boite.prepend(vignette(visuel.type, visuel.id, visuel.nom, visuel.taille || "grande"));
      const x = fiche(visuel.type, visuel.id);
      if (x) {
        const el = document.createElement("small");
        el.append(credit(x));
        texte.append(el);
      }
    }
    boite.hidden = false;
  }
  function placer(x, y) {
    const gauche = Math.min(x + 14, innerWidth - boite.offsetWidth - 8);
    const haut = y + 16 + boite.offsetHeight > innerHeight ? y - boite.offsetHeight - 10 : y + 16;
    boite.style.left = `${Math.max(8, gauche)}px`;
    boite.style.top = `${Math.max(8, haut)}px`;
  }
  function montrer(e, lignes) {
    courant = e.currentTarget;
    remplir(lignes, null);
    placer(e.clientX, e.clientY);
  }
  function cacher() {
    courant = null;
    boite.hidden = true;
  }

  // lignes: the texts (or a function giving them), the first one in bold;
  // visuel: { type, id, nom } of the picture, if any; taille "zoom": the largest size
  function survol(el, lignes, visuel = null) {
    const viser = () => {
      if (courant === el && !boite.hidden) return;
      courant = el;
      remplir(typeof lignes === "function" ? lignes() : lignes, visuel);
    };
    const suivre = (e) => {
      tactile = e.pointerType === "touch";
      viser();
      placer(e.clientX, e.clientY);
    };
    el.addEventListener("pointerenter", suivre);
    el.addEventListener("pointermove", suivre);
    // a finger leaves as soon as it is lifted: the bubble then stays until the next touch
    el.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") cacher(); });
    el.addEventListener("focus", () => {
      if (!clavier) return; // a click also gives the focus
      viser();
      const r = el.getBoundingClientRect();
      placer(r.left, r.bottom - 8);
    });
    el.addEventListener("blur", cacher);
    return el;
  }
  addEventListener("keydown", (e) => {
    clavier = true;
    tactile = false;
    if (e.key === "Escape") cacher();
  }, true);
  addEventListener("pointerdown", (e) => {
    clavier = false;
    if (!courant?.contains(e.target)) cacher();
  }, true);
  addEventListener("scroll", () => { if (tactile) cacher(); }, { passive: true, capture: true });

  return { charger(d) { images = d; }, fiche, vignette, avecLogo, montrer, cacher, survol };
})();
