"""The pages of the site and the local files they need."""

import re

from construire_site import copier_page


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
