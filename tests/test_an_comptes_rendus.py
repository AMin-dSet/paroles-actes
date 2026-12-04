from datetime import datetime

from an_comptes_rendus import parse_seance

XML = """<?xml version='1.0' encoding='UTF-8'?>
<compteRendu xmlns="http://schemas.assemblee-nationale.fr/referentiel">
  <uid>CRSANR5L17S2027O1N087</uid>
  <seanceRef>RUANR5L17S2027IDS31102</seanceRef>
  <metadonnees>
    <dateSeance>20261203150000000</dateSeance>
    <numSeance>87</numSeance>
    <etat>provisoire</etat>
  </metadonnees>
  <contenu>
    <point nivpoint="1" valeur_ptsodj="1" ordre_absolu_seance="5"
           code_grammaire="TITRE_TEXTE_DISCUSSION" valeur=" (n[[o]] 3534)">
      <orateurs/>
      <texte>Droit de retrait en période de canicule</texte>
      <paragraphe valeur_ptsodj="1" ordre_absolu_seance="13" id_acteur="PA841419"
                  id_mandat="PM843005" code_grammaire="PAROLE_GENERIQUE" id_syceron="42">
        <orateurs><orateur><nom>M. Damien Girard</nom><id>841419</id>
          <qualite>rapporteur</qualite></orateur></orateurs>
        <texte>Je viens vous parler.<br/>Ce texte<italique> (Applaudissements sur les
          bancs du groupe EcoS)</italique>, protège.<italique> (Exclamations)</italique>
          Amendement n<exposant>o</exposant><lienAdt id_syceron="1"> 25</lienAdt>.</texte>
      </paragraphe>
    </point>
  </contenu>
</compteRendu>
""".encode()


def test_parse_seance():
    seance, points, interventions = parse_seance(XML)
    assert seance["compte_rendu_uid"] == "CRSANR5L17S2027O1N087"
    assert seance["date_seance"] == datetime(2026, 12, 3, 15, 0)
    assert seance["etat"] == "provisoire"
    assert points == [
        {
            "compte_rendu_uid": "CRSANR5L17S2027O1N087",
            "ordre_absolu_seance": 5,
            "valeur_ptsodj": "1",
            "nivpoint": "1",
            "code_grammaire": "TITRE_TEXTE_DISCUSSION",
            "titre": "Droit de retrait en période de canicule",
            "valeur": "(n[[o]] 3534)",
        }
    ]
    (i,) = interventions
    assert i["id_acteur"] == "PA841419" and i["orateur_qualite"] == "rapporteur"
    assert i["texte"] == "Je viens vous parler.\nCe texte, protège. Amendement no 25."
    assert i["didascalies"] == "(Applaudissements sur les bancs du groupe EcoS)\n(Exclamations)"
    assert i["amendements"] == "25"
