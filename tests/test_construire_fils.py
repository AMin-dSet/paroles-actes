"""Data of the law threads (no database)."""

import csv
import re

import yaml
from construire_fils import insecables
from construire_site import SITE_SRC

SEEDS = SITE_SRC.parent / "dbt" / "seeds"


def lire(nom: str) -> list[dict]:
    with open(SEEDS / nom, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_insecables_keeps_quotes_and_marks_with_their_word():
    assert insecables("la loi « se borne » à : voir ?") == (
        "la loi «\u00a0se borne\u00a0» à\u00a0: voir\u00a0?"
    )
    assert insecables("https://exemple.fr/a ?b") == "https://exemple.fr/a ?b"
    assert insecables(None) is None
    assert insecables(12) == 12


def test_the_page_names_every_kind_of_step():
    """A nature accepted by dbt but unknown to fil.js would show « undefined »."""
    seeds = yaml.safe_load((SEEDS / "_seeds.yml").read_text(encoding="utf-8"))["seeds"]
    etapes = next(s for s in seeds if s["name"] == "fils_etapes")
    nature = next(c for c in etapes["columns"] if c["name"] == "nature")
    acceptees = nature["data_tests"][0]["accepted_values"]["arguments"]["values"]
    script = (SITE_SRC / "fil.js").read_text(encoding="utf-8")
    nommees = re.search(r"const NATURES = \{(.*?)\};", script, re.S).group(1)
    assert set(acceptees) == set(re.findall(r"(\w+): \"", nommees))


def test_a_change_names_its_text_and_article_the_way_the_page_cuts_them():
    """The page writes « Loi Duplomb », then « article 5 »: one comma at most."""
    for c in lire("fils_changements.csv"):
        assert c["acte"].count(",") <= 1, c["sujet"]
        assert bool(c["loi_numero"]) <= (", article " in c["acte"]), c["sujet"]


def test_a_text_written_by_an_ai_says_so():
    for fil in lire("fils.csv"):
        assert "intelligence artificielle" in fil["redige_par"]
    script = (SITE_SRC / "fil.js").read_text(encoding="utf-8")
    # once under an event, once on the page of a law
    assert script.count("mention(fil)") == 2
