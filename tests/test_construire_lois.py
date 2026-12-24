"""Data of the laws tab (no database)."""

import json

from construire_lois import debut_expose, liens_utiles, par_cle


def test_debut_expose_keeps_whole_paragraphs_and_drops_the_salutation():
    texte = ["Mesdames, Messieurs,", "a" * 60, "b" * 30, "c" * 30]
    assert debut_expose(texte, 100) == (["a" * 60, "b" * 30], True)
    assert debut_expose(texte, 1000) == (["a" * 60, "b" * 30, "c" * 30], False)


def test_debut_expose_never_cuts_a_first_long_paragraph():
    assert debut_expose(["a" * 500, "b"], 100) == (["a" * 500], True)
    assert debut_expose(None) == ([], False)


def test_liens_utiles_keeps_the_explanation_of_vie_publique():
    liens = [
        {"libelle": "Rapport", "url": "https://www.senat.fr/rap/l25-262.html"},
        {"libelle": "Comprendre la loi", "url": "https://www.vie-publique.fr/loi/1"},
        {"libelle": "Sans adresse", "url": None},
    ]
    assert liens_utiles(json.dumps(liens)) == {"vie_publique": "https://www.vie-publique.fr/loi/1"}
    assert liens_utiles(None) == {}


def test_par_cle_groups_rows_and_gives_nothing_for_an_unknown_key():
    groupes = par_cle([("a", 1, 2), ("b", 3, 4), ("a", 5, 6)])
    assert groupes["a"] == [[1, 2], [5, 6]]
    assert groupes["z"] == []
