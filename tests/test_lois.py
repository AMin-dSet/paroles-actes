"""Laws: legislative files of the Assemblée, DOLE and Journal officiel (no network)."""

import io
import json
import tarfile

import an_dossiers
import lois_publiees as lp

TP = [
    "(1) Travaux préparatoires : loi n° 2026-1234.",
    "Sénat :",
    "Projet de loi n° 33 (2024-2025) ;",
    "Discussion les 11 et 12 mars 2025 et adoption, après engagement de la procédure accélérée, "
    "le 12 mars 2025 (TA n° 78, 2024-2025).",
    "Assemblée nationale :",
    "Projet de loi, adopté par le Sénat, (n° 1112) ;",
    "Rapport de M. Bothorel, au nom de la commission spéciale, n° 1779 ;",
    "Discussion les 9 et 10 novembre 2026 et adoption le 1er décembre 2026 (TA n° 66).",
    "Conseil constitutionnel :",
    "Décision n° 2026-900 DC du 18 décembre 2026 publiée au Journal officiel de ce jour.",
]


def test_lire_travaux_gives_assembly_texts_and_dated_readings():
    t = lp.lire_travaux(TP)
    assert t["textes_an"] == ["B1112", "B1779", "BTA0066"]
    assert json.loads(t["lectures"]) == [
        {"chambre": "Sénat", "date": "2025-03-12"},
        {"chambre": "Assemblée nationale", "date": "2026-12-01"},
        {"chambre": "Conseil constitutionnel", "date": "2026-12-18"},
    ]


def test_numero_et_date_of_a_dole_title():
    titre = "LOI n° 2026-1185 du 16 décembre 2026 visant à… du 24 juin 2024"
    assert lp.numero_et_date(titre) == ("2026-1185", "2026-12-16")
    titre = "LOI constitutionnelle n° 2024-200 du 8 mars 2024 relative à la liberté"
    assert lp.numero_et_date(titre) == ("2024-200", "2024-03-08")
    assert lp.numero_et_date("Projet de loi de finances pour 2027") == (None, None)


def test_date_fr():
    assert lp.date_fr("adoption le 1er août 2026") == "2026-08-01"
    assert lp.date_fr("sans date") is None


def loi(titre="LOI n° 2026-1 du 2 janvier 2026 visant à tester (1)", nature="LOI"):
    return (
        f"<TEXTE_VERSION><META><ID>JORFTEXT1</ID><NATURE>{nature}</NATURE><NUM>2026-1</NUM>"
        "<DATE_PUBLI>2026-01-03</DATE_PUBLI><DATE_TEXTE>2026-01-02</DATE_TEXTE>"
        f"<TITREFULL>{titre}</TITREFULL></META>"
        "<TP><CONTENU><p>Assemblée nationale :</p><p>Proposition de loi n° 12 ;</p></CONTENU></TP>"
        "</TEXTE_VERSION>"
    ).encode()


def test_parse_jo_keeps_laws_only():
    d = lp.parse_jo(loi())
    assert d["titre"] == "LOI n° 2026-1 du 2 janvier 2026 visant à tester"
    assert d["textes_an"] == ["B0012"]
    assert lp.parse_jo(loi(nature="DECRET")) is None
    assert (
        lp.parse_jo(loi("LOI n° 2026-1 du 2 janvier 2026 visant à tester (rectificatif)")) is None
    )


def test_parse_jo_finds_the_note_outside_its_field():
    ailleurs = (
        loi()
        .replace(b"<TP>", b"<SM>(1) Travaux pr\xc3\xa9paratoires : loi. <br/>")
        .replace(b"</TP>", b"</SM>")
    )
    assert lp.parse_jo(ailleurs)["textes_an"] == ["B0012"]


def test_paragraphes_drops_markup_and_keeps_blocks():
    noeud = lp.ET.fromstring(
        "<X><p>L'<strong>article 1<sup>er</sup></strong> vise</p><p> </p><p>B</p></X>"
    )
    assert lp.paragraphes(noeud) == ["L'article 1er vise", "B"]


def test_archives_since_the_latest_full_one():
    page = "".join(
        f'<a href="{n}">{n}</a>'
        for n in (
            "DOLE_20261107-210000.tar.gz",
            "Freemium_dole_global_20261108-140000.tar.gz",
            "DOLE_20261112-210355.tar.gz",
            "DOLE_presentation.pdf",
        )
    )
    assert lp.a_garder(lp.lister("DOLE", page)) == [
        "Freemium_dole_global_20261108-140000.tar.gz",
        "DOLE_20261112-210355.tar.gz",
    ]


def test_fichiers_xml_reads_the_wanted_folder_of_an_archive():
    tampon = io.BytesIO()
    with tarfile.open(fileobj=tampon, mode="w:gz") as t:
        for nom in ("x/texte/version/a.xml", "x/article/b.xml", "x/texte/version/c.txt"):
            info = tarfile.TarInfo(nom)
            info.size = 1
            t.addfile(info, io.BytesIO(b"1"))
    assert len(list(lp.fichiers_xml(tampon.getvalue(), "/texte/version/"))) == 1


def proposition(**champs):
    return {
        "document": {
            "uid": "PIONANR5L17B0466",
            "legislature": "17",
            "provenance": "Texte Déposé",
            "dossierRef": "DLR5L17N1",
            "titres": {"titrePrincipal": "proposition de loi", "titrePrincipalCourt": "Retraites"},
            "classification": {
                "famille": {"depot": {"code": "INITDEP"}},
                "type": {"code": "PION"},
                "sousType": None,
            },
            "cycleDeVie": {"chrono": {"dateDepot": "2024-10-22T00:00:00.000+02:00"}},
            "auteurs": {"auteur": {"acteur": {"acteurRef": "PA1", "qualite": "auteur"}}},
            "coSignataires": {
                "coSignataire": [
                    {
                        "acteur": {"acteurRef": "PA2"},
                        "dateRetraitCosignature": {"@xsi:nil": "true"},
                    },
                    {"acteur": {"acteurRef": "PA3"}, "dateRetraitCosignature": "2024-11-04"},
                    {"organe": {"organeRef": "PO1"}},
                ]
            },
            **champs,
        }
    }


def test_parse_proposition_keeps_authors_and_standing_signatures():
    p = an_dossiers.parse_proposition(proposition())
    assert (p["titre"], p["date_depot"], p["legislature"]) == ("Retraites", "2024-10-22", 17)
    assert p["auteurs"] == ["PA1"]
    # PA3 took their signature back; a whole group is not a person
    assert p["cosignataires"] == ["PA2"]


def test_parse_proposition_leaves_out_other_documents():
    lire = an_dossiers.parse_proposition
    assert lire({}) is None
    # adopted text, text of the Senate, government bill
    assert lire(proposition(provenance="Séance")) is None
    assert lire(proposition(uid="PIONSNR5S299B0123")) is None
    projet = {"famille": {"depot": {"code": "INITDEP"}}, "type": {"code": "PRJL"}}
    assert lire(proposition(classification=projet)) is None


def test_parse_dossier_flattens_the_steps_and_reads_the_promulgation():
    d, actes = an_dossiers.parse_dossier(
        {
            "dossierParlementaire": {
                "uid": "DLR5L17N1",
                "legislature": "17",
                "titreDossier": {"titre": "Tester", "titreChemin": "tester"},
                "procedureParlementaire": {"libelle": "Proposition de loi ordinaire"},
                "initiateur": {"acteurs": {"acteur": {"acteurRef": "PA1"}}},
                "actesLegislatifs": {
                    "acteLegislatif": [
                        {
                            "codeActe": "AN1",
                            "actesLegislatifs": {
                                "acteLegislatif": {
                                    "codeActe": "AN1-DEBATS-DEC",
                                    "dateActe": "2026-10-12T00:00:00.000+02:00",
                                    "statutConclusion": {"libelle": "adoptée"},
                                    "voteRefs": {"voteRef": "VTANR5L17V8693"},
                                    "textesAssocies": {
                                        "texteAssocie": {"refTexteAssocie": "PIONANR5L17BTA0352"}
                                    },
                                }
                            },
                        },
                        {
                            "codeActe": "PROM-PUB",
                            "dateActe": "2026-12-23T00:00:00.000+01:00",
                            "codeLoi": "2026-1238",
                            "titreLoi": "visant à tester",
                            "infoJO": {"dateJO": "2026-12-24+01:00", "referenceNOR": "ECOX1"},
                        },
                    ]
                },
            }
        }
    )
    assert (d["loi_numero"], d["loi_date"], d["jo_date"]) == (
        "2026-1238",
        "2026-12-23",
        "2026-12-24",
    )
    assert d["initiateurs"] == ["PA1"]
    assert [(a["ordre"], a["profondeur"], a["code_acte"]) for a in actes] == [
        (0, 0, "AN1"),
        (1, 1, "AN1-DEBATS-DEC"),
        (2, 0, "PROM-PUB"),
    ]
    assert actes[1]["scrutins"] == ["VTANR5L17V8693"]
    assert actes[1]["textes"] == ["PIONANR5L17BTA0352"]
