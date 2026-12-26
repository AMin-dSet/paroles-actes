"""Published archives: only the changes are downloaded, and the copy is always right."""

import random
import re
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import archive_publiee as ap
import pytest


def archive(chemin, fichiers: dict[str, bytes], jour: int = 1):
    """jour: date of the files, which changes at each publication."""
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, octets in fichiers.items():
            z.writestr(zipfile.ZipInfo(nom, (2026, 12, jour, 0, 0, 0)), octets)
    return chemin


def contenu(chemin) -> dict[str, bytes]:
    with zipfile.ZipFile(chemin) as z:
        return {n: z.read(n) for n in z.namelist()}


@pytest.fixture
def fichiers():
    hasard = random.Random(1)  # does not compress: 80 files of 20 kB
    return {f"json/{i}.json": hasard.randbytes(20_000) for i in range(80)}


@pytest.fixture
def serveur(tmp_path, monkeypatch):
    """A server of one archive that counts the bytes sent; its flaws can be switched on."""

    class Serveur(BaseHTTPRequestHandler):
        fichier = tmp_path / "publie.zip"
        plages = True  # answers to partial requests
        coupures = 0  # answers to cut halfway
        apres = None  # called after the first answer
        envoyes = 0

        def do_GET(self):
            ici = type(self)
            octets = ici.fichier.read_bytes()
            etag = f'"{hash(octets):x}"'
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
            partiel = m and ici.plages and self.headers.get("If-Range", etag) == etag
            if partiel:
                total = len(octets)
                debut = int(m[1]) if m[1] else max(0, total - int(m[2]))
                fin = int(m[2]) + 1 if m[1] else total
                octets = octets[debut:fin]
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {debut}-{fin - 1}/{total}")
            else:
                self.send_response(200)
            self.send_header("ETag", etag)
            self.send_header("Content-Length", str(len(octets)))
            self.end_headers()
            if ici.coupures:
                ici.coupures -= 1
                octets = octets[: len(octets) // 2]
            try:
                self.wfile.write(octets)
                ici.envoyes += len(octets)
            except ConnectionError:
                pass  # the client does not want a whole answer
            if ici.apres:
                suite, ici.apres = ici.apres, None
                suite()

        def log_message(self, *args):
            pass

    monkeypatch.setattr(ap.time, "sleep", lambda s: None)
    monkeypatch.setenv("NO_PROXY", "*")
    http = ThreadingHTTPServer(("127.0.0.1", 0), Serveur)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    Serveur.url = f"http://127.0.0.1:{http.server_port}/publie.zip"
    yield Serveur
    http.shutdown()
    http.server_close()


def changer(fichiers: dict[str, bytes]) -> dict[str, bytes]:
    """Next publication: one file modified, one new, one gone, all in another order."""
    suite = {**fichiers, "json/40.json": b"corrige" * 500, "json/80.json": b"nouveau" * 500}
    del suite["json/3.json"]
    noms = list(suite)
    random.Random(2).shuffle(noms)
    return {n: suite[n] for n in noms}


def test_only_new_and_changed_files_are_downloaded(serveur, fichiers, tmp_path, capsys):
    copie = archive(tmp_path / "copie.zip", fichiers)
    suite = changer(fichiers)
    archive(serveur.fichier, suite, jour=2)
    ap.synchroniser(serveur.url, copie)
    assert contenu(copie) == suite
    assert "2 fichiers nouveaux ou modifiés sur 80" in capsys.readouterr().out
    assert serveur.envoyes < serveur.fichier.stat().st_size / 10
    assert not list(tmp_path.glob("*.part"))


def test_earlier_copy_is_kept_when_the_new_one_has_another_name(serveur, fichiers, tmp_path):
    avant = archive(tmp_path / "avant.zip", fichiers)
    suite = changer(fichiers)
    archive(serveur.fichier, suite, jour=2)
    ap.synchroniser(serveur.url, tmp_path / "apres.zip", avant)
    assert contenu(tmp_path / "apres.zip") == suite
    assert contenu(avant) == fichiers


def test_same_contents_published_again(serveur, fichiers, tmp_path):
    copie = archive(tmp_path / "copie.zip", fichiers)
    avant = ap.empreinte([copie])
    archive(serveur.fichier, dict(reversed(fichiers.items())), jour=2)
    ap.synchroniser(serveur.url, copie)
    assert ap.empreinte([copie]) == avant
    assert serveur.envoyes <= ap.FIN
    archive(serveur.fichier, changer(fichiers), jour=3)
    ap.synchroniser(serveur.url, copie)
    assert ap.empreinte([copie]) != avant


def test_table_longer_than_the_first_read(serveur, tmp_path):
    petits = {f"json/{'x' * 80}{i}.json": b"%d" % i for i in range(1000)}
    copie = archive(tmp_path / "copie.zip", petits)
    suite = {**petits, "json/nouveau.json": b"nouveau"}
    archive(serveur.fichier, suite, jour=2)
    ap.synchroniser(serveur.url, copie)
    assert contenu(copie) == suite


@pytest.mark.parametrize("cas", ["pas de copie", "sans plages", "copie abîmée", "pas un zip"])
def test_whole_archive_when_the_partial_way_is_not_possible(
    cas, serveur, fichiers, tmp_path, capsys
):
    copie = archive(tmp_path / "copie.zip", fichiers)
    if cas == "pas de copie":
        copie.unlink()
    elif cas == "sans plages":
        serveur.plages = False
    elif cas == "copie abîmée":  # one byte of a file that has not changed
        octets = bytearray(copie.read_bytes())
        octets[500_000] ^= 1
        copie.write_bytes(octets)
    else:
        copie.write_bytes(b"page d'erreur")
    suite = changer(fichiers)
    archive(serveur.fichier, suite, jour=2)
    ap.synchroniser(serveur.url, copie)
    assert contenu(copie) == suite
    assert "téléchargée en entier" in capsys.readouterr().out


def test_archive_replaced_while_it_is_read(serveur, fichiers, tmp_path, capsys):
    copie = archive(tmp_path / "copie.zip", fichiers)
    suite = changer(fichiers)
    archive(serveur.fichier, suite, jour=2)
    derniere = {**suite, "json/81.json": b"dernier"}
    serveur.apres = lambda: archive(serveur.fichier, derniere, jour=3)
    ap.synchroniser(serveur.url, copie)
    assert contenu(copie) == derniere
    assert "publiée à nouveau pendant la lecture" in capsys.readouterr().out


def test_cut_download_is_tried_again(serveur, fichiers, tmp_path, capsys):
    copie = archive(tmp_path / "copie.zip", fichiers)
    suite = changer(fichiers)
    archive(serveur.fichier, suite, jour=2)
    serveur.coupures = 2
    ap.synchroniser(serveur.url, copie)
    assert contenu(copie) == suite
    assert "téléchargement interrompu" in capsys.readouterr().out


def test_copy_is_kept_when_the_download_fails(serveur, fichiers, tmp_path):
    copie = archive(tmp_path / "copie.zip", fichiers)
    archive(serveur.fichier, changer(fichiers), jour=2)
    serveur.coupures = 100
    with pytest.raises(ap.requests.RequestException):
        ap.synchroniser(serveur.url, copie)
    assert contenu(copie) == fichiers
