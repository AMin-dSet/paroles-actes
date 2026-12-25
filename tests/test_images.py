"""Pictures of Wikimedia Commons: whose they are, whether they are free, their copies."""

import wikimedia
from construire_images import copier_images


def test_surname_guards_against_a_wrong_number():
    lignes = [
        {"an": "1", "nom": "Vincent Descœur", "image": "http://c/Special:FilePath/V%20D.jpg"},
        {"an": "2", "nom": "Christine Cloarec", "image": "http://c/Special:FilePath/C.jpg"},
        {"an": "3", "nom": "Quelqu'un d'ailleurs", "image": "http://c/Special:FilePath/Q.jpg"},
    ]
    noms = {"PA1": "Descoeur", "PA2": "Le Nabour"}
    assert wikimedia.par_numero(lignes, noms) == {"PA1": ["V D.jpg"]}


def test_birth_date_needs_the_whole_surname_and_one_person():
    def ne(p, jour, nom):
        return {"p": p, "naissance": f"{jour}T00:00:00Z", "nom": nom, "image": f"http://c/{p}.jpg"}

    lignes = [
        ne("Q1", "1963-10-11", "Marta de Cidrac"),
        ne("Q2", "1963-10-11", "Luiz Pereira de Aguiar"),
        ne("Q3", "1957-07-01", "Pierre Laurent"),
        ne("Q4", "1957-07-01", "Pierre Laurent"),
    ]
    personnes = {
        "PA1": ("de Cidrac", "1963-10-11"),
        "PA2": ("Laurent", "1957-07-01"),
        "PA3": ("Dupont", "1957-07-01"),
    }
    assert wikimedia.par_naissance(lignes, personnes) == {"PA1": ["Q1.jpg"]}


def info(licence, auteur="<a href='x'>Jeanne&nbsp;Photo</a>", date="2024-03-02 10:00:00"):
    return {
        "url": "https://c/original.jpg",
        "thumburl": "https://c/250px-original.jpg",
        "descriptionurl": "https://c/File:original.jpg",
        "extmetadata": {
            "LicenseShortName": {"value": licence},
            "Artist": {"value": auteur},
            "DateTimeOriginal": {"value": date},
        },
    }


def test_only_free_licences_are_kept():
    for libre in ("CC BY-SA 4.0", "CC0", "Public domain", "Licence Ouverte", "European Parliament"):
        assert wikimedia.fiche(info(libre)), libre
    for autre in ("", "GFDL 1.2", "Fair use", "CC BY-NC 4.0", "CC BY-ND 2.0", "Copyrighted"):
        assert wikimedia.fiche(info(autre)) is None, autre


def test_credit_is_plain_text():
    fiche = wikimedia.fiche(info("CC BY 4.0"))
    assert fiche["auteur"] == "Jeanne Photo"
    assert fiche["vignette"] == "https://c/250px-original.jpg"
    assert fiche["annee"] == 2024
    assert wikimedia.fiche(info("CC0", auteur=""))["auteur"] == "auteur inconnu"


def test_latest_picture_wins_and_failed_downloads_are_left_out(tmp_path, monkeypatch):
    connues = {
        f: wikimedia.fiche(info("CC0", date=d)) | {"vignette": f"https://c/{f}"}
        for f, d in (("ancienne.jpg", "2012"), ("recente.jpg", "2025"), ("perdue.jpg", "2020"))
    }
    monkeypatch.setattr(
        wikimedia, "fiches", lambda noms, _l: [(n, connues[n]) for n in noms if n in connues]
    )

    def telecharger(url, chemin):
        if "perdue" in url:
            raise wikimedia.requests.ConnectionError("coupure")
        chemin.write_bytes(b"image")

    monkeypatch.setattr(wikimedia, "telecharger", telecharger)
    monkeypatch.setattr(wikimedia, "MAX_ECHECS", 0.5)
    lignes = wikimedia.collecter(
        {
            ("personne", "PA1"): (["ancienne.jpg", "recente.jpg"], ""),
            ("personne", "PA2"): (["perdue.jpg"], ""),
            ("personne", "PA3"): (["sans licence.jpg"], ""),
        },
        tmp_path,
    )
    assert [(x["cible_id"], x["fichier"]) for x in lignes] == [("PA1", "recente.jpg")]
    assert (tmp_path / lignes[0]["copie"]).exists()


def test_site_only_holds_the_pictures_in_use(tmp_path):
    source, cible = tmp_path / "raw", tmp_path / "site"
    source.mkdir()
    (source / "a.jpg").write_bytes(b"a")
    (source / "b.jpg").write_bytes(b"b")
    assert copier_images({"a.jpg", "b.jpg"}, source, cible) == {"a.jpg", "b.jpg"}
    assert copier_images({"b.jpg", "absente.jpg"}, source, cible) == {"b.jpg"}
    assert [p.name for p in cible.iterdir()] == ["b.jpg"]
