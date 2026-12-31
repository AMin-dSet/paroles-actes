"""Data of the parties tab (no database)."""

import pytest
from construire_partis import votes_du_parti

RANGS = {"V1": 0, "V2": 1, "V3": 2, "V4": 3, "V5": 4}


def test_votes_du_parti_follows_the_order_of_the_list():
    lettres, decomptes, partages = votes_du_parti(
        [
            ("V3", "contre", True, False, 0, 40, 1, 60),
            ("V1", "pour", True, True, 20, 9, 0, 60),
        ],
        RANGS,
    )
    # no group on the days of V2, V4 and V5
    assert lettres == "p.c.."
    assert decomptes == [[20, 9, 0, 60], 0, [0, 40, 1, 60], 0, 0]
    assert partages == [0]


def test_a_tie_is_not_a_vote_with_too_few_voters():
    votes = [("V1", None, True, True, 5, 5, 0, 60), ("V2", None, False, False, 1, 1, 0, 60)]
    lettres, _, partages = votes_du_parti(votes, RANGS)
    assert lettres == "x-..."
    assert partages == [0]


def test_a_motion_most_of_the_group_did_not_vote():
    lettres, decomptes, _ = votes_du_parti([("V2", "pas_pour", True, False, 4, 0, 0, 66)], RANGS)
    assert lettres == ".s..."
    assert decomptes[1] == [4, 0, 0, 66]


def test_votes_du_parti_refuses_an_unknown_position():
    with pytest.raises(KeyError):
        votes_du_parti([("V1", "peut-être", True, False, 1, 0, 0, 2)], RANGS)
