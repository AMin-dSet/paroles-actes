from mediacloud import requete, variantes


def test_variantes_voyelle_ajoute_elisions():
    v = variantes("Assemblée  nationale")
    assert v[0] == "Assemblée nationale"
    assert "l'Assemblée nationale" in v and "l’Assemblée nationale" in v
    assert "d'Assemblée nationale" in v and "qu’Assemblée nationale" in v
    assert len(v) == 7


def test_variantes_h_muet_et_consonne():
    assert "l'hémicycle" in variantes("hémicycle")
    assert variantes("Macron") == ["Macron"]


def test_requete_or_de_phrases():
    assert requete("Macron") == '"Macron"'
    assert requete("extrême droite").count(" OR ") == 6
