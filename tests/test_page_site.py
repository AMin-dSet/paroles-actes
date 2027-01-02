"""The pages of the site and the local files they need."""

import re

from construire_site import SITE_SRC, copier_page


def test_copier_page_brings_every_local_file_the_pages_ask_for(tmp_path):
    copier_page(tmp_path)
    pages = list(tmp_path.glob("*.html"))
    assert pages
    for page in pages:
        html = page.read_text(encoding="utf-8")
        demandes = re.findall(r'(?:src|href)="([^"#:]+)"', html)
        for liste in re.findall(r'srcset="([^"]+)"', html):
            demandes += [image.split()[0] for image in liste.split(",")]
        # donnees/ is written by the build, not copied
        manquants = [d for d in demandes if d[:8] != "donnees/" and not (tmp_path / d).is_file()]
        assert not manquants, f"{page.name} : {manquants}"


def test_scripts_import_every_shared_function_they_use():
    """A name of outils.js used without being imported stops the page only when reached."""
    exportes = re.search(r"return \{([^}]*)\};\s*\}\)\(\);", lire("outils.js")).group(1)
    exportes = {nom.strip() for nom in exportes.split(",") if nom.strip()}
    for page in ("app.js", "fil.js", "lois.js", "fiche.js", "elus.js", "partis.js"):
        script = lire(page)
        importes = re.search(r"const \{([^}]*)\}\s*= Outils", script).group(1)
        importes = {nom.strip() for nom in importes.split(",") if nom.strip()}
        assert importes <= exportes, page
        for nom in exportes - importes:
            if re.search(rf"\b(const|function) {nom}\b", script):
                continue  # the page has its own
            assert not re.search(rf"(?<![\w.$]){nom}[(\[]|\({nom}\)", script), f"{page} : {nom}"


def test_the_two_profiles_give_what_the_shared_page_asks_for():
    """fiche.js calls P.xxx and P.mots.xxx: a missing one stops the page only when reached."""
    fiche = lire("fiche.js")
    demandes = set(re.findall(r"\bP\.(\w+)(?!\w|\?\.)", fiche)) - {"mots"}
    mots = set(re.findall(r"\bP\.mots\.(\w+)", fiche))
    assert len(demandes) > 10 and len(mots) > 10
    for page in ("elus.js", "partis.js"):
        profil = re.search(r"Fiche\(\{(.*?)\n  \}\); // fiche\.js", lire(page), re.S).group(1)
        for nom in demandes | mots:
            assert re.search(rf"(?<![\w.]){nom}(?=[:,])", profil), f"{page} : {nom}"


def lire(nom: str) -> str:
    return (SITE_SRC / nom).read_text(encoding="utf-8")
