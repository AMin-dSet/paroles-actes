"""Unit tests for the website export helpers (no database)."""

import re
from datetime import date

from construire_site import (
    ajouter_membres,
    ecrire,
    extrait,
    normaliser,
    reduire_termes,
    rubrique,
    semaines,
)
from graph_positions import reference_url


def test_normaliser_keeps_the_position_of_each_character():
    texte = "L’État  français"
    norme, index = normaliser(texte)
    assert norme == "l'etat francais"
    assert len(norme) == len(index)
    assert texte[index[norme.index("francais")]] == "f"


def test_normaliser_drops_separate_accents_without_shifting_the_index():
    # "é" written as e + combining accent: the accent disappears from the text only
    norme, index = normaliser("e\u0301te\u0301 fini")
    assert norme == "ete fini"
    assert index == [0, 2, 3, 5, 6, 7, 8, 9]


def test_extrait_quotes_exact_source_text_and_whole_word():
    texte = "Monsieur le ministre, l’immigration régulière baisse."
    avant, mot, apres = extrait(texte, re.compile(r"\bimmigr"))
    assert mot == "immigration"
    assert avant + mot + apres == texte


def test_extrait_cuts_at_word_limits_and_says_so():
    texte = "mot " * 100 + "retraites" + " fin" * 100
    avant, mot, apres = extrait(texte, re.compile(r"\bretraites?\b"), contexte=30)
    assert mot == "retraites"
    assert avant.startswith("… mot") and apres.endswith("fin …")
    assert len(avant) < 40 and len(apres) < 40


def test_extrait_without_match():
    assert extrait("rien ici", re.compile("retraite")) is None


def test_reduire_termes_merges_plurals_and_absorbed_words():
    termes = [("emmanuel", 44), ("racistes", 28), ("emmanuel macron", 44), ("raciste", 22)]
    assert reduire_termes(termes) == [("racistes", 28), ("emmanuel macron", 44)]


def test_reduire_termes_keeps_a_word_mostly_used_alone():
    termes = [("immigration", 336), ("immigration massive", 30)]
    assert reduire_termes(termes) == termes


def test_reduire_termes_does_not_match_inside_words():
    # "port" is not part of "transport maritime"
    assert len(reduire_termes([("port", 5), ("transport maritime", 5)])) == 2


def test_semaines_sums_days_under_their_monday():
    points = [(date(2026, 12, 1), 1, 10), (date(2026, 12, 6), 2, 5), (date(2026, 12, 7), 0, 3)]
    assert semaines(points) == [(date(2026, 11, 30), 3, 15), (date(2026, 12, 7), 0, 3)]


def test_rubrique_covers_every_outlet_type():
    assert rubrique("presse quotidienne régionale") == "Presse quotidienne"
    assert rubrique("chaîne parlementaire") == "Radios et télévisions"
    assert rubrique("type inconnu") == "Autres"


def test_ecrire_produces_a_script(tmp_path):
    ecrire(tmp_path / "d" / "x.js", "theme", {"titre": "a\u2028b", "jour": date(2026, 12, 1)})
    contenu = (tmp_path / "d" / "x.js").read_text(encoding="utf-8")
    assert contenu == 'window.PA.theme({"titre":"a b","jour":"2026-12-01"});\n'


def test_reference_url_of_a_vote_keeps_its_legislature():
    url = reference_url("an_scrutin", "VTANR5L17V2957")
    assert url == "https://www.assemblee-nationale.fr/dyn/17/scrutins/2957"


def test_reference_url_of_a_sitting():
    url = reference_url("an_seance", "CRSANR5L16S2024O1N069")
    assert (
        url
        == "https://www.assemblee-nationale.fr/dyn/16/comptes-rendus/seance/CRSANR5L16S2024O1N069"
    )


def test_reference_url_without_reference():
    assert reference_url("an_texte", None) is None


def test_ajouter_membres_only_where_both_measures_exist():
    dila = [[date(2024, 1, 1), 18, 129], [date(2024, 2, 1), 36, 178]]
    ajouter_membres(dila, [(date(2024, 2, 1), 10, 31.54), (date(2024, 3, 1), 4, 40.0)])
    assert dila == [[date(2024, 1, 1), 18, 129], [date(2024, 2, 1), 36, 178, 10, 31.5]]
