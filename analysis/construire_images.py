"""Portraits and logos of the website: the pictures and their credits.

Called by construire_site.py. The pictures were chosen and downloaded by
ingestion/images/wikimedia.py; stg_images gives who they show, their author and their
licence. Only those of people, groups and parties are copied next to the pages.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import duckdb

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "images"
DOSSIER = Path("images") / "personnes-et-groupes"  # same folder in site/bulle.js


def copier_images(voulues: set[str], source: Path, cible: Path) -> set[str]:
    """Bring the wanted pictures to the site and drop the others; gives those at hand."""
    cible.mkdir(parents=True, exist_ok=True)
    presentes = {nom for nom in voulues if (source / nom).is_file()}
    for nom in presentes:
        if not (cible / nom).exists():  # the name changes with the picture
            shutil.copyfile(source / nom, cible / nom)
    for ancienne in cible.iterdir():
        if ancienne.name not in presentes:
            ancienne.unlink()
    return presentes


def construire_images(
    con: duckdb.DuckDBPyConnection,
    out: Path,
    ecrire: Callable[[Path, str, object], int],
    source: Path = RAW_DIR,
) -> int:
    """Write donnees/images.js and copy the pictures; gives their number."""
    lignes = con.execute(
        """select i.type_cible, i.cible_id, i.copie,
                  coalesce(p.nom_complet, a.prenom || ' ' || a.nom, i.cible_id) as nom,
                  i.legende, i.auteur, i.licence, i.page_url, i.licence_url
           from stg_images i
           left join int_personnes__familles p
               on i.type_cible = 'personne' and p.personne_id = i.cible_id
           left join stg_an__acteurs a on i.type_cible = 'personne' and a.acteur_ref = i.cible_id
           order by i.type_cible, i.cible_id"""
    ).fetchall()
    presentes = copier_images({x[2] for x in lignes}, source, out / DOSSIER)
    images: dict[str, dict[str, list]] = {"personne": {}, "groupe": {}, "parti": {}}
    for type_cible, cible_id, copie, *reste in lignes:
        if copie in presentes:
            # file, name, caption, author, licence, page of the file, page of the licence
            images[type_cible][cible_id] = [copie, *reste]
    ecrire(out / "donnees" / "images.js", "images", images)
    return sum(len(x) for x in images.values())
