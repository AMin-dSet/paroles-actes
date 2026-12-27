"""Unit tests for the AN roll-call parser (no network, no database)."""

import json
import zipfile

import pandas as pd
from an_scrutins import as_list, load_acteurs, parse_scrutin, to_int


def _payload(groupes):
    return {
        "scrutin": {
            "uid": "VTANR5L17V1",
            "numero": "1",
            "dateScrutin": "2024-10-08",
            "legislature": "17",
            "titre": "l'ensemble du projet de loi X (première lecture).",
            "typeVote": {"codeTypeVote": "SPO"},
            "sort": {"code": "adopté"},
            "syntheseVote": {
                "nombreVotants": "3",
                "decompte": {"pour": "2", "contre": "1", "abstentions": "0"},
            },
            "ventilationVotes": {"organe": {"groupes": {"groupe": groupes}}},
        }
    }


def test_as_list_normalises_single_dict_and_null():
    assert as_list(None) == []
    assert as_list({"a": 1}) == [{"a": 1}]
    assert as_list([1, 2]) == [1, 2]


def test_to_int_tolerates_bad_values():
    assert to_int("12") == 12
    assert to_int(None) is None
    assert to_int("n/a") is None


def test_parse_scrutin_handles_single_voter_as_dict():
    # AN JSON gives a dict (not a list) when there is a single voter.
    groupe = {
        "organeRef": "PO1",
        "vote": {
            "decompteNominatif": {
                "pours": {"votant": [{"acteurRef": "PA1"}, {"acteurRef": "PA2"}]},
                "contres": {"votant": {"acteurRef": "PA3", "parDelegation": "true"}},
                "abstentions": None,
                "nonVotants": None,
            }
        },
    }
    scrutin, votes = parse_scrutin(_payload(groupe))

    assert scrutin["scrutin_uid"] == "VTANR5L17V1"
    assert scrutin["nb_votants"] == 3
    assert scrutin["type_vote"] == "SPO"
    assert [(v["acteur_ref"], v["position"]) for v in votes] == [
        ("PA1", "pour"),
        ("PA2", "pour"),
        ("PA3", "contre"),
    ]
    assert votes[2]["par_delegation"] is True
    assert all(v["groupe_ref"] == "PO1" for v in votes)


def test_parse_scrutin_without_ventilation():
    payload = _payload([])
    payload["scrutin"]["ventilationVotes"] = None
    _, votes = parse_scrutin(payload)
    assert votes == []


def test_load_acteurs_gives_the_constituency_of_a_deputy_only(tmp_path):
    lieu = {"departement": "Lozère", "numDepartement": "48", "numCirco": "1"}
    mandats = [
        {
            "uid": "PM1",
            "typeOrgane": "ASSEMBLEE",
            "organes": {"organeRef": "PO1"},
            "election": {"lieu": lieu},
        },
        {"uid": "PM2", "typeOrgane": "GP", "organes": {"organeRef": "PO2"}},
    ]
    acteur = {"uid": {"#text": "PA1"}, "etatCivil": {}, "mandats": {"mandat": mandats}}
    chemin = tmp_path / "acteurs.zip"
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("json/acteur/PA1.json", json.dumps({"acteur": acteur}))
    _, lus = load_acteurs(chemin)
    lus = lus.set_index("mandat_ref")
    assert (lus.loc["PM1", "departement"], lus.loc["PM1", "num_circo"]) == ("Lozère", 1)
    assert pd.isna(lus.loc["PM2", "departement"])
