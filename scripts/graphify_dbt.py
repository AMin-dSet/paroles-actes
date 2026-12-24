"""Refresh the graphify code graph and add the dbt lineage to it.

graphify cannot read Jinja, so ref() and source() leave no edge in its graph. dbt has
already resolved them in dbt/target/manifest.json: this script copies those dependencies
into graphify-out/graph.json.

The edges are stamped _origin=semantic: graphify replaces its "ast" layer whenever a file
changes but carries the semantic one, and drops both when the file is deleted. This is an
internal format (checked with graphifyy 0.9.133), so the edges are counted again after
graphify has rewritten the graph, and the script fails if some were lost.

Usage: python scripts/graphify_dbt.py [--racine DIR]   (run by `make graphe` and `make build`)
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MARQUE = "dbt_manifest"


def chemin(noeud: dict) -> str:
    """Path from the repository root (dbt writes backslashes on Windows)."""
    return "dbt/" + noeud["original_file_path"].replace("\\", "/")


def compter(graphe: dict) -> int:
    return sum(lien.get("context") == MARQUE for lien in graphe["links"])


def injecter(graphe: dict, manifest: dict) -> dict:
    """Return the graph with the dbt lineage, replacing what a previous run added."""
    noeuds = [n for n in graphe["nodes"] if not (n.get("metadata") or {}).get(MARQUE)]
    liens = [lien for lien in graphe["links"] if lien.get("context") != MARQUE]
    # graphify already has one node per .sql file, labelled with the file name
    fichiers = {
        n["source_file"]: n["id"]
        for n in noeuds
        if n.get("source_file") and n["label"] == PurePosixPath(n["source_file"]).name
    }
    projet = manifest["metadata"]["project_name"]
    ids: dict[str, str] = {}

    def ajouter(uid: str, label: str, fichier: str) -> None:
        ids[uid] = "dbt_" + uid.replace(".", "_")
        noeuds.append(
            {
                "id": ids[uid],
                "label": label,
                "norm_label": label.lower(),
                "_origin": "semantic",
                "file_type": "concept",
                "source_file": fichier,
                "source_location": None,
                "metadata": {MARQUE: True},
            }
        )

    lecteurs: dict[str, list[str]] = {}
    for uid, n in manifest["nodes"].items():
        fichier = chemin(n)
        if fichier in fichiers:
            ids[uid] = fichiers[fichier]
            for parent in n["depends_on"].get("nodes", []):
                lecteurs.setdefault(parent, []).append(fichier)
        elif n["resource_type"] == "seed":
            ajouter(uid, n["name"], fichier)
    for uid, n in manifest["macros"].items():
        if n["package_name"] == projet and chemin(n) in fichiers:
            ids[uid] = fichiers[chemin(n)]
    for uid, n in manifest["sources"].items():
        # Sources are declared in YAML files, which .graphifyignore excludes: graphify would
        # prune nodes attached to them. Attach each one to the first model that reads it.
        if uid in lecteurs:
            ajouter(uid, f"{n['source_name']}.{n['name']}", min(lecteurs[uid]))

    for uid, n in manifest["nodes"].items():
        if uid not in ids:
            continue  # generic tests (unique, not_null...) have no file of their own
        dependances = n["depends_on"].get("nodes", []) + n["depends_on"].get("macros", [])
        for parent in dependances:
            if parent in ids:
                liens.append(
                    {
                        "source": ids[uid],
                        "target": ids[parent],
                        "relation": "references",
                        "context": MARQUE,
                        "_origin": "semantic",
                        "confidence": "EXTRACTED",
                        "confidence_score": 1.0,
                        "source_file": chemin(n),
                        "source_location": None,
                        "weight": 1.0,
                    }
                )
    return {**graphe, "nodes": noeuds, "links": liens}


def graphify(racine: Path, *args: str) -> None:
    # GRAPHIFY_BACKEND=none: never call an LLM, even if an API key is set
    env = {**os.environ, "GRAPHIFY_BACKEND": "none", "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run(
        ["graphify", *args], cwd=racine, env=env, capture_output=True, encoding="utf-8"
    )
    if r.returncode:
        sys.exit(f"graphify {' '.join(args)} a échoué :\n{r.stdout}{r.stderr}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--racine", type=Path, default=ROOT, help="repository to index")
    racine = parser.parse_args().racine.resolve()

    if not shutil.which("graphify"):
        print("graphify n'est pas installé : graphe non mis à jour (voir README).")
        return
    chemin_manifest = racine / "dbt/target/manifest.json"
    if not chemin_manifest.exists():
        sys.exit("dbt/target/manifest.json absent : lancer `make graphe` ou `make build`.")

    chemin_graphe = racine / "graphify-out/graph.json"
    graphify(racine, "update", ".")
    graphe = json.loads(chemin_graphe.read_text(encoding="utf-8"))
    manifest = json.loads(chemin_manifest.read_text(encoding="utf-8"))
    graphe = injecter(graphe, manifest)
    chemin_graphe.write_text(json.dumps(graphe, ensure_ascii=False, indent=2), encoding="utf-8")
    graphify(racine, "cluster-only", ".", "--no-label")  # report and communities with dbt

    attendus = compter(graphe)
    restants = compter(json.loads(chemin_graphe.read_text(encoding="utf-8")))
    if restants != attendus:
        sys.exit(
            f"graphify n'a gardé que {restants} liens dbt sur {attendus} : son format interne a "
            "sans doute changé, revenir à la version indiquée dans le README."
        )
    print(f"Graphe à jour : {len(graphe['nodes'])} nœuds, {restants} liens dbt.")


if __name__ == "__main__":
    main()
