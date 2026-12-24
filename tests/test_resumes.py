"""Summaries of vie-publique.fr: reading the feed and keeping its versions (no network)."""

from datetime import datetime

import pytest
import resumes_vie_publique as r


def flux(*items: str) -> bytes:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<rss xmlns:dc="http://purl.org/dc/elements/1.1/" version="2.0"><channel>'
        f"{''.join(items)}</channel></rss>"
    ).encode()


def item(titre: str, resume: str, numero: int = 304942) -> str:
    return (
        f"<item><title>{titre}</title>"
        f"<link>http://www.vie-publique.fr/loi/{numero}-titre?egn-publisher=dila_vp</link>"
        '<dc:date><time datetime="2026-12-24T07:30:32Z">2026-12-24</time></dc:date>'
        f"<dc:type>Proposition de loi</dc:type><dc:description>{resume}</dc:description></item>"
    )


def test_parse_reads_the_text_the_address_and_the_date():
    # no-break spaces in the title, entities escaped twice in the summary (old copies)
    (x,) = r.parse(
        flux(item("Loi du\u00a023 décembre 2026", "L&amp;#039;achat, 5\u00a0% de plus."))
    )
    assert x["texte_id"] == 304942
    assert x["titre"] == "Loi du 23 décembre 2026"
    assert x["resume"] == "L'achat, 5\u00a0% de plus."
    assert x["url"] == "https://www.vie-publique.fr/loi/304942-titre"
    assert x["date_maj"] == "2026-12-24"


def test_parse_leaves_out_a_text_without_summary():
    assert len(r.parse(flux(item("Loi A", ""), item("Loi B", "Résumé.", 2)))) == 1


@pytest.mark.parametrize("reponse", [b"<html><p>Temporarily Offline</html>", flux(), b""])
def test_parse_refuses_what_is_not_the_feed(reponse):
    with pytest.raises(ValueError):
        r.parse(reponse)


def test_signature_changes_with_the_texts_only():
    a, b = item("Loi A", "Un.", 1), item("Loi B", "Deux.", 2)
    assert r.signature(r.parse(flux(a, b))) == r.signature(r.parse(flux(b, a)))
    assert r.signature(r.parse(flux(a, b))) != r.signature(
        r.parse(flux(a, item("Loi B", "Trois.", 2)))
    )


def test_versions_keep_the_bill_then_the_law(tmp_path):
    projet, loi = item("Proposition de loi", "Avant."), item("Loi du 23 décembre 2026", "Après.")
    r.garder(flux(projet), tmp_path / "archive_20261001000000.xml.gz")
    r.garder(flux(projet), tmp_path / "archive_20261101000000.xml.gz")
    r.garder(flux(loi), tmp_path / "flux_20261224080000.xml.gz")
    avant, apres = r.versions(tmp_path)
    assert (avant["resume"], apres["resume"]) == ("Avant.", "Après.")
    assert avant["premiere_vue"] == datetime(2026, 10, 1)
    assert avant["derniere_vue"] == datetime(2026, 11, 1)


def test_collecter_flux_keeps_a_copy_only_when_something_changed(tmp_path, monkeypatch):
    monkeypatch.setattr(r, "telecharger", lambda url: flux(item("Loi A", "Un.")))
    r.garder(flux(item("Loi A", "Un.")), tmp_path / "flux_20260101000000.xml.gz")
    r.collecter_flux(tmp_path)
    assert len(r.copies(tmp_path)) == 1
    monkeypatch.setattr(r, "telecharger", lambda url: flux(item("Loi A", "Réécrit.")))
    r.collecter_flux(tmp_path)
    assert len(r.copies(tmp_path)) == 2
