from datetime import UTC, datetime

from youtube import (
    debut_chaine,
    duree_secondes,
    ids_recents,
    ligne_chaine,
    ligne_video,
    parse_entree,
)

DEPUIS = datetime(2024, 6, 9, tzinfo=UTC)
NOW = datetime(2026, 12, 3, tzinfo=UTC)


def test_parse_entree_formes_acceptees():
    uc = "UC9hHeywcPBnLglqnQRaNShQ"
    assert parse_entree(f"https://www.youtube.com/channel/{uc}") == (uc, None)
    assert parse_entree(uc) == (uc, None)
    assert parse_entree("https://www.youtube.com/@Clemovitch") == (None, "@Clemovitch")
    assert parse_entree("https://www.youtube.com/@Clemovitch/videos") == (None, "@Clemovitch")
    # handles with accents arrive percent-encoded when copied from a browser
    assert parse_entree("https://www.youtube.com/@LeCanardR%C3%A9fractaire") == (
        None,
        "@LeCanardRéfractaire",
    )
    assert parse_entree("https://www.youtube.com/watch?v=abc") == (None, None)
    assert parse_entree("n'importe quoi") == (None, None)


def test_duree_secondes():
    assert duree_secondes("PT1H2M3S") == 3723
    assert duree_secondes("PT59S") == 59
    assert duree_secondes("P1DT2H") == 93600
    assert duree_secondes("P0D") == 0
    assert duree_secondes(None) is None
    assert duree_secondes("1:02") is None


def _item(video_id, published):
    cd = {"videoId": video_id}
    if published:
        cd["videoPublishedAt"] = published
    return {"contentDetails": cd}


def test_ids_recents_garde_la_periode_et_ignore_les_privees():
    page = [
        _item("a", "2025-01-01T10:00:00Z"),
        _item("prive", None),
        _item("b", "2024-06-08T23:59:59Z"),
    ]
    assert ids_recents(page, DEPUIS) == (["a"], True)


def test_ids_recents_arrete_quand_toute_la_page_est_ancienne():
    page = [_item("x", "2023-01-01T00:00:00Z"), _item("y", "2022-01-01T00:00:00Z")]
    assert ids_recents(page, DEPUIS) == ([], False)


def test_ligne_video():
    item = {
        "id": "vid1",
        "snippet": {
            "channelId": "UCx",
            "title": "Titre",
            "description": "",
            "publishedAt": "2025-03-01T12:00:00Z",
            "tags": ["a", "b"],
            "categoryId": "25",
            "defaultAudioLanguage": "fr",
        },
        "statistics": {"viewCount": "1000", "commentCount": "5"},
        "contentDetails": {"duration": "PT2M"},
        "topicDetails": {"topicCategories": ["https://en.wikipedia.org/wiki/Politics"]},
        "paidProductPlacementDetails": {"hasPaidProductPlacement": True},
        "liveStreamingDetails": {"actualStartTime": "2025-03-01T12:00:00Z"},
    }
    row = ligne_video(item, NOW)
    assert row["duree_s"] == 120 and row["format_court"] is True
    assert row["direct"] is True and row["placement_produit"] is True
    assert row["vues"] == 1000 and row["likes"] is None and row["nb_commentaires"] == 5
    assert row["description"] is None and row["tags"] == "a|b" and row["sujets"] == "Politics"
    assert row["date_publication"] == datetime(2025, 3, 1, 12, tzinfo=UTC)


def test_ligne_chaine_abonnes_masques():
    item = {
        "id": "UCx",
        "snippet": {"title": "Nom", "customUrl": "@nom", "publishedAt": "2015-01-01T00:00:00Z"},
        "statistics": {"hiddenSubscriberCount": True, "viewCount": "10", "videoCount": "2"},
        "contentDetails": {"relatedPlaylists": {"uploads": "UUx"}},
    }
    row = ligne_chaine(item, NOW)
    assert row["abonnes"] is None and row["playlist_uploads"] == "UUx"


def test_debut_chaine_incremental():
    derniere = datetime(2026, 11, 30, tzinfo=UTC)
    assert debut_chaine(DEPUIS, derniere, complet=False) == datetime(2026, 10, 31, tzinfo=UTC)
    assert debut_chaine(DEPUIS, derniere, complet=True) == DEPUIS
    assert debut_chaine(DEPUIS, None, complet=False) == DEPUIS
    # never before the global window
    assert debut_chaine(DEPUIS, datetime(2024, 6, 20, tzinfo=UTC), complet=False) == DEPUIS
