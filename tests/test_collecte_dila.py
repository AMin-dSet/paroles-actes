"""DILA collection: when to download, what to delete, and turns on the warehouse."""

import io
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import collecte_dila
import pytest
from planifie import base_reservee

PUBLIE = datetime(2026, 12, 19, 5, 0, 12, tzinfo=UTC)
COMMUN = Path(__file__).resolve().parents[1] / "ingestion" / "common"


@pytest.fixture
def etapes(tmp_path, monkeypatch):
    """A collection without network, warehouse nor dbt; lists the steps it runs."""
    faites = []

    def telecharger(chemin):
        faites.append("download")
        chemin.write_text("[]", encoding="utf-8")

    def etape(nom, code=0):
        return lambda *a: faites.append(nom) or code

    monkeypatch.setattr(collecte_dila, "ETAT", tmp_path / "etat.txt")
    monkeypatch.setattr(
        collecte_dila.derniere_publication, "__defaults__", (tmp_path / "etat.txt",)
    )
    monkeypatch.setattr(collecte_dila.fichier, "__defaults__", (tmp_path,))
    monkeypatch.setattr(collecte_dila, "publication_en_ligne", lambda: PUBLIE)
    monkeypatch.setattr(collecte_dila, "download", telecharger)
    monkeypatch.setattr(collecte_dila, "run", etape("load"))
    monkeypatch.setattr(collecte_dila, "dbt_build", etape("dbt"))
    monkeypatch.setattr(
        collecte_dila, "base_reservee", lambda log: base_reservee(log, tmp_path / "v.lock")
    )
    return faites


def test_new_publication_is_loaded_once(etapes):
    assert collecte_dila.collecter(io.StringIO(), forcer=False) == 0
    assert etapes == ["download", "load", "dbt"]
    log = io.StringIO()
    assert collecte_dila.collecter(log, forcer=False) == 0
    assert etapes == ["download", "load", "dbt"]
    assert "rien de nouveau" in log.getvalue()


def test_failed_build_is_tried_again_and_keeps_the_previous_file(etapes, tmp_path, monkeypatch):
    ancien = tmp_path / "vp_discours_publie_2026-12-18_0500.json"
    ancien.touch()
    monkeypatch.setattr(collecte_dila, "dbt_build", lambda *a: 1)
    assert collecte_dila.collecter(io.StringIO(), forcer=False) == 1
    assert collecte_dila.derniere_publication() is None
    assert ancien.exists()


def test_only_earlier_files_of_this_script_are_deleted(etapes, tmp_path):
    ancien = tmp_path / "vp_discours_publie_2026-12-18_0500.json"
    a_la_main = tmp_path / "vp_discours_2026-12-04.json"
    ancien.touch()
    a_la_main.touch()
    collecte_dila.collecter(io.StringIO(), forcer=False)
    assert not ancien.exists()
    assert a_la_main.exists()
    assert collecte_dila.fichier(PUBLIE).exists()


def test_unreadable_state_means_never_loaded(tmp_path):
    assert collecte_dila.derniere_publication(tmp_path / "absent.txt") is None
    f = tmp_path / "etat.txt"
    f.write_text("pas une date", encoding="utf-8")
    assert collecte_dila.derniere_publication(f) is None


def test_two_collections_take_turns(tmp_path):
    verrou = tmp_path / "collecte.lock"
    code = (
        "import sys, time; from planifie import base_reservee; from pathlib import Path\n"
        "with base_reservee(sys.stderr, Path(sys.argv[1])):\n"
        "    print('pris', flush=True); time.sleep(1.5)\n"
    )
    autre = subprocess.Popen(
        [sys.executable, "-c", code, str(verrou)], cwd=COMMUN, stdout=subprocess.PIPE, text=True
    )
    try:
        assert autre.stdout.readline().strip() == "pris"
        with pytest.raises(TimeoutError), base_reservee(io.StringIO(), verrou, 0, 0.05):
            pass
        log = io.StringIO()
        with base_reservee(log, verrou, attente_max=20, pause=0.05):
            assert "base libre" in log.getvalue()
    finally:
        autre.wait(timeout=20)
        autre.stdout.close()
