"""Data of the deputies tab (no database)."""

from datetime import date

import pytest
from construire_elus import chaine_votes, rang_mois

RANGS = {"V1": 0, "V2": 1, "V3": 2, "V4": 3, "V5": 4}


def test_chaine_votes_has_one_letter_per_vote_in_order():
    votes = [("V4", "abstention", "contre"), ("V2", "pour", "pour"), ("V3", None, "pour")]
    # V1 and V5: not a deputy that day, unlike V3 where they did not vote
    assert chaine_votes(votes, RANGS) == (".p-a.", ".ppc.")


def test_chaine_votes_on_a_motion_the_group_did_not_vote():
    assert chaine_votes([("V1", "pour", "pas_pour")], RANGS) == ("p....", "s....")


def test_chaine_votes_refuses_an_unknown_position():
    with pytest.raises(KeyError):
        chaine_votes([("V1", "peut-être", None)], RANGS)


def test_rang_mois_counts_from_june_2022():
    assert rang_mois(date(2022, 6, 19)) == 0
    assert rang_mois(date(2023, 1, 1)) == 7
    assert rang_mois(date(2026, 12, 31)) == 54
