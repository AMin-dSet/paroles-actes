from datetime import UTC, datetime

from bluesky import ligne_post, nom_fichier
from decouvrir_comptes_bluesky import handle_propre

DID = "did:plc:abc"
T = datetime(2026, 12, 5, tzinfo=UTC)


def item(**post) -> dict:
    base = {
        "uri": "at://did:plc:abc/app.bsky.feed.post/1",
        "cid": "c1",
        "author": {"did": DID, "handle": "x.bsky.social"},
        "record": {"text": "Bonjour", "createdAt": "2026-12-01T10:00:00Z", "langs": ["fr"]},
        "indexedAt": "2026-12-01T10:00:01Z",
        "likeCount": 3,
    }
    return {"post": {**base, **post}}


def test_post_ecrit_par_le_compte():
    ligne = ligne_post(item(), DID, T)
    assert ligne["texte"] == "Bonjour" and ligne["langues"] == "fr"
    assert ligne["reponse_a"] is None and ligne["cite"] is None and ligne["nb_likes"] == 3


def test_republication_et_post_d_autrui_ecartes():
    rp = {**item(), "reason": {"$type": "app.bsky.feed.defs#reasonRepost"}}
    assert ligne_post(rp, DID, T) is None
    autre = item(author={"did": "did:plc:autre", "handle": "y.bsky.social"})
    assert ligne_post(autre, DID, T) is None


def test_post_epingle_garde():
    epingle = {**item(), "reason": {"$type": "app.bsky.feed.defs#reasonPin"}}
    assert ligne_post(epingle, DID, T) is not None


def test_reponse_citation_et_lien():
    rec = {
        "text": "Oui",
        "createdAt": "2026-12-01T10:00:00Z",
        "reply": {"parent": {"uri": "at://p"}, "root": {"uri": "at://r"}},
        "embed": {
            "$type": "app.bsky.embed.recordWithMedia",
            "record": {"record": {"uri": "at://cite"}},
        },
    }
    ligne = ligne_post(item(record=rec), DID, T)
    assert (ligne["reponse_a"], ligne["fil_racine"], ligne["cite"]) == (
        "at://p",
        "at://r",
        "at://cite",
    )
    lien = {
        "text": "Lire",
        "embed": {"$type": "app.bsky.embed.external", "external": {"uri": "https://ex.fr"}},
    }
    assert ligne_post(item(record=lien), DID, T)["lien_externe"] == "https://ex.fr"


def test_noms_et_handles():
    assert nom_fichier("did:plc:abc") == "did_plc_abc"
    assert handle_propre("@Nom.bsky.social") == "nom.bsky.social"
    assert handle_propre("https://bsky.app/profile/nom.fr/") == "nom.fr"
