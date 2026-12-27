"""Automatic update: what is loaded, what is done again after a failure, and the lock."""

import io
import json
import subprocess
import sys
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import mise_a_jour as maj
import pytest
from planifie import base_reservee

PUBLIE = datetime(2026, 12, 19, 5, 0, 12, tzinfo=UTC)
COMMUN = Path(__file__).resolve().parents[1] / "ingestion" / "common"


@pytest.fixture
def lancer(tmp_path, monkeypatch):
    """Updates one published file without network nor database.

    lancer(echecs) gives (success, steps run); a step whose command contains one of
    `echecs` fails.
    """
    etat = tmp_path / "etat.json"
    monkeypatch.setattr(maj.lire_etat, "__defaults__", (etat,))
    monkeypatch.setattr(maj.ecrire_etat, "__defaults__", (etat,))
    monkeypatch.setattr(maj, "publication", lambda url: PUBLIE)
    monkeypatch.setattr(maj, "base_reservee", lambda log: base_reservee(log, tmp_path / "v.lock"))
    source = maj.Source("dila", ("https://exemple.fr/f",), lambda version: ["charger.py"])

    def une_fois(*echecs, forcer=(), log=None):
        faites = []

        def run(commande, dossier, log):
            nom = next(
                n for n in ("charger.py", "construire_site.py", "build") if n in " ".join(commande)
            )
            faites.append(nom)
            return int(nom in echecs)

        monkeypatch.setattr(maj, "run", run)
        return maj.mettre_a_jour([source], set(forcer), log or io.StringIO()), faites

    une_fois.source = source
    return une_fois


TOUT = ["charger.py", "build", "construire_site.py"]


def test_new_publication_is_loaded_once(lancer):
    assert lancer() == (True, TOUT)
    log = io.StringIO()
    assert lancer(log=log) == (True, [])
    assert "rien de nouveau" in log.getvalue()
    assert lancer(forcer=["dila"]) == (True, TOUT)


def test_failed_load_is_tried_again(lancer):
    assert lancer("charger.py") == (False, ["charger.py"])
    assert lancer() == (True, TOUT)


def test_failed_build_is_done_again_without_loading_again(lancer):
    assert lancer("build") == (False, ["charger.py", "build"])
    assert lancer() == (True, ["build", "construire_site.py"])
    assert lancer() == (True, [])


def test_failed_site_is_done_again_alone(lancer):
    assert lancer("construire_site.py") == (False, TOUT)
    assert lancer() == (True, ["construire_site.py"])


@pytest.fixture
def publier(lancer, tmp_path, monkeypatch):
    """publier(text) publishes an archive with this text in it, at a new date."""
    zip_local, script = tmp_path / "votes.zip", tmp_path / "charger.py"
    script.write_text("# version 1", encoding="utf-8")
    monkeypatch.setattr(maj, "ROOT", tmp_path)
    monkeypatch.setattr(lancer.source, "archives", lambda version: [zip_local])
    dates = iter(PUBLIE + timedelta(hours=h) for h in range(1, 100))

    def une_fois(texte):
        with zipfile.ZipFile(zip_local, "w") as z:
            z.writestr("scrutin.json", texte)
        quand = next(dates)
        monkeypatch.setattr(maj, "publication", lambda url: quand)

    une_fois.script = script
    return une_fois


def test_same_contents_published_again_are_not_loaded_again(lancer, publier):
    publier("a")
    assert lancer() == (True, TOUT)
    publier("a")
    log = io.StringIO()
    assert lancer(log=log) == (True, [])
    assert "même contenu" in log.getvalue()
    assert "rien de nouveau" not in log.getvalue()
    assert lancer(forcer=["dila"]) == (True, TOUT)
    publier("b")
    assert lancer() == (True, TOUT)


def test_archive_is_loaded_again_after_a_failed_load_or_a_new_script(lancer, publier):
    publier("a")
    assert lancer("charger.py") == (False, ["charger.py"])
    assert lancer() == (True, TOUT)
    publier("b")
    assert lancer("charger.py") == (False, ["charger.py"])
    publier("a")  # the last contents fully loaded, but the base may hold half of b
    assert lancer() == (True, TOUT)
    publier.script.write_text("# version 2", encoding="utf-8")
    publier("a")
    assert lancer() == (True, TOUT)


def test_damaged_archive_does_not_stop_the_other_sources(lancer, monkeypatch):
    def abimee(version):
        raise zipfile.BadZipFile("File is not a zip file")

    monkeypatch.setattr(lancer.source, "preparer", abimee)
    log = io.StringIO()
    assert lancer(log=log) == (False, [])
    assert "BadZipFile" in log.getvalue()


def test_each_archive_of_the_assemblee_can_be_compared(tmp_path, monkeypatch):
    """The archives compared are those the loading command reads."""
    for module in (maj.an_comptes_rendus, maj.an_scrutins, maj.an_dossiers):
        monkeypatch.setattr(module, "RAW_DIR", tmp_path)
    recues = []

    def synchroniser(url, dest, base=None):
        dest.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(dest, "w") as z:
            z.writestr("a", url)
        recues.append(dest)

    monkeypatch.setattr(maj, "synchroniser", synchroniser)
    for nom in ("debats", "votes", "dossiers"):
        source = next(s for s in maj.SOURCES if s.nom == nom)
        recues.clear()
        commande = source.preparer(PUBLIE.isoformat())
        archives = source.archives(PUBLIE.isoformat())
        assert set(recues) <= set(archives)
        assert (maj.ICI.parent / commande[0]).exists()
        if nom == "debats":
            assert [str(a) for a in archives] == commande[2::2]


def test_unreachable_server_does_not_stop_the_other_sources(lancer, monkeypatch):
    def coupure(url):
        raise maj.requests.ConnectionError("pas de réseau")

    monkeypatch.setattr(maj, "publication", coupure)
    log = io.StringIO()
    assert lancer(log=log) == (False, [])
    assert "ConnectionError" in log.getvalue()


def test_laws_are_loaded_when_a_new_archive_appears(monkeypatch):
    lois = next(s for s in maj.SOURCES if s.nom == "lois")
    monkeypatch.setattr(lois, "derniere", lambda: "DOLE_2 JORF_2")
    maintenant = datetime(2026, 12, 24)
    assert lois.version("DOLE_1 JORF_2", maintenant) == "DOLE_2 JORF_2"
    assert lois.version("DOLE_2 JORF_2", maintenant) is None


def test_press_waits_six_hours():
    presse = next(s for s in maj.SOURCES if s.nom == "presse")
    midi = datetime(2026, 12, 6, 12, 0)
    assert presse.version(None, midi) == "2026-12-06T12:00:00"
    assert presse.version("2026-12-06T06:00:01", midi) is None
    assert presse.version("2026-12-06T06:00:00", midi) == "2026-12-06T12:00:00"


def test_images_wait_a_week():
    images = next(s for s in maj.SOURCES if s.nom == "images")
    midi = datetime(2026, 12, 25, 12, 0)
    assert images.version(None, midi) == "2026-12-25T12:00:00"
    assert images.version("2026-12-19T12:00:00", midi) is None
    assert images.version("2026-12-18T12:00:00", midi) == "2026-12-25T12:00:00"


def test_only_earlier_files_of_this_script_are_deleted(tmp_path):
    actuel = tmp_path / maj.nom_publie("vp_discours", PUBLIE.isoformat(), ".json")
    ancien = tmp_path / "vp_discours_publie_2026-12-18_0500.json"
    for f in (actuel, ancien, tmp_path / "vp_discours_2026-12-04.json"):
        f.touch()
    assert actuel.name == "vp_discours_publie_2026-12-19_0500.json"
    assert maj.perimes(actuel, "vp_discours") == [ancien]


def test_unreadable_state_means_nothing_loaded(tmp_path):
    vide = {"charge": {}, "contenu": {}, "a_refaire": []}
    f = tmp_path / "etat.json"
    assert maj.lire_etat(f) == vide
    f.write_text("pas du json", encoding="utf-8")
    assert maj.lire_etat(f) == vide
    f.write_text(json.dumps({"autre": 1}), encoding="utf-8")
    assert maj.lire_etat(f) == vide
    # written before the contents were kept
    f.write_text(json.dumps({"charge": {"votes": "v"}, "a_refaire": []}), encoding="utf-8")
    assert maj.lire_etat(f) == {"charge": {"votes": "v"}, "contenu": {}, "a_refaire": []}


def test_two_updates_take_turns(tmp_path):
    verrou = tmp_path / "v.lock"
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
