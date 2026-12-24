from graphify_dbt import compter, injecter


def noeud_sql(fichier):
    nom = fichier.rsplit("/", 1)[-1]
    return {"id": nom, "label": nom, "source_file": fichier, "_origin": "ast"}


def noeud_dbt(genre, fichier, nodes=(), macros=()):
    return {
        "resource_type": genre,
        "name": fichier.rsplit("\\", 1)[-1].split(".")[0],
        "original_file_path": fichier,
        "depends_on": {"nodes": list(nodes), "macros": list(macros)},
    }


GRAPHE = {
    "nodes": [
        noeud_sql("dbt/models/stg_a.sql"),
        noeud_sql("dbt/models/mart_b.sql"),
        noeud_sql("dbt/macros/wilson.sql"),
    ],
    "links": [{"source": "x", "target": "y", "context": "call"}],
}
MANIFEST = {
    "metadata": {"project_name": "p"},
    "nodes": {
        "model.p.stg_a": noeud_dbt("model", "models\\stg_a.sql", ["source.p.brut.a"]),
        "model.p.mart_b": noeud_dbt(
            "model",
            "models\\mart_b.sql",
            ["model.p.stg_a", "seed.p.themes"],
            ["macro.p.wilson", "macro.dbt.is_incremental"],
        ),
        "seed.p.themes": noeud_dbt("seed", "seeds\\themes.csv"),
        "test.p.unique_a": noeud_dbt("test", "models\\_a.yml", ["model.p.stg_a"]),
    },
    "sources": {
        "source.p.brut.a": {"source_name": "brut", "name": "a"},
        "source.p.brut.inutilisee": {"source_name": "brut", "name": "inutilisee"},
    },
    "macros": {
        "macro.p.wilson": {"package_name": "p", "original_file_path": "macros\\wilson.sql"},
        "macro.dbt.is_incremental": {"package_name": "dbt", "original_file_path": "macros\\i.sql"},
    },
}


def test_injecter_links_models_seeds_sources_and_macros():
    g = injecter(GRAPHE, MANIFEST)
    liens = {(e["source"], e["target"]) for e in g["links"] if e["context"] == "dbt_manifest"}
    assert liens == {
        ("stg_a.sql", "dbt_source_p_brut_a"),
        ("mart_b.sql", "stg_a.sql"),
        ("mart_b.sql", "dbt_seed_p_themes"),
        ("mart_b.sql", "wilson.sql"),
    }
    assert GRAPHE["links"][0] in g["links"]


def test_injecter_attaches_sources_to_a_model_and_not_to_the_ignored_yaml():
    g = injecter(GRAPHE, MANIFEST)
    source = next(n for n in g["nodes"] if n["label"] == "brut.a")
    assert source["source_file"] == "dbt/models/stg_a.sql"
    assert source["_origin"] == "semantic"


def test_injecter_twice_changes_nothing():
    une_fois = injecter(GRAPHE, MANIFEST)
    assert injecter(une_fois, MANIFEST) == une_fois
    assert compter(une_fois) == 4
