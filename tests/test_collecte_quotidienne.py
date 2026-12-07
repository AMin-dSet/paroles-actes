from datetime import datetime

from collecte_quotidienne import derniere_collecte, doit_collecter

MAINTENANT = datetime(2026, 12, 6, 9, 0)


def test_collecte_sans_historique():
    assert doit_collecter(None, MAINTENANT, 6)


def test_collecte_ignoree_si_recente():
    assert not doit_collecter(datetime(2026, 12, 6, 4, 0), MAINTENANT, 6)


def test_collecte_si_assez_ancienne():
    assert doit_collecter(datetime(2026, 12, 6, 3, 0), MAINTENANT, 6)
    assert doit_collecter(datetime(2026, 12, 5, 19, 0), MAINTENANT, 6)


def test_etat_illisible_ou_absent(tmp_path):
    assert derniere_collecte(tmp_path / "absent.txt") is None
    f = tmp_path / "derniere_collecte.txt"
    f.write_text("pas une date", encoding="utf-8")
    assert derniere_collecte(f) is None
    f.write_text("2026-12-05T19:00:01\n", encoding="utf-8")
    assert derniere_collecte(f) == datetime(2026, 12, 5, 19, 0, 1)
