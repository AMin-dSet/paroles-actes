# Paroles & Actes

Outil open source pour confronter ce que disent les acteurs politiques français (presse, débats, réseaux sociaux) à ce qu'ils font (votes, amendements, alliances), afin de mesurer la **cohérence** de leurs positions dans le temps.

> Statut : projet en démarrage. Rien n'est encore stable. Le premier module (votes de l'Assemblée nationale) existe sous forme de prototype.

## Objectifs

- Établir pour chaque acteur (personne, groupe parlementaire, parti) un **profil de positions** par thème, à partir de faits vérifiables.
- Mesurer l'**écart entre discours et actes** et l'**évolution** des positions dans le temps.
- Cartographier les **alliances réelles** (votes communs, cosignatures d'amendements) face aux alliances affichées.
- Repérer les **éléments de langage** et les **cadres** (formulations concurrentes sur un même thème) et suivre leur circulation entre parlement, presse et réseaux.
- Décrire la **structure des médias** (propriété, financement) et tester, sans le postuler, son lien avec le traitement de l'information.

## Principes méthodologiques

Ces principes valent autant que le code. Toute contribution doit les respecter.

1. **Symétrie** : mêmes métriques, mêmes seuils, mêmes sources pour tous les partis et toutes les personnes.
2. **Mesurer et montrer, pas qualifier** : l'outil constate des écarts sourcés, il ne prête pas d'intentions. Une incohérence apparente n'est ni un mensonge ni une preuve de mauvaise foi (évolution légitime, vote tactique, texte aux contenus multiples). Les cas ambigus sont affichés comme tels.
3. **Éclairer, pas désabuser** : montrer aussi les cohérences et les engagements tenus.
4. **Traçabilité** : chaque indicateur renvoie à ses sources (scrutin, compte rendu, article, URL, date de collecte).
5. **Validation et reproductibilité** : chaque indicateur a une fiche méthodologique dans `docs/methodologie/` (définition, corpus, validation, limites, version). Sans fiche ni validation, il est marqué « expérimental ».
6. **Limites et incertitude affichées** : un vote n'est pas une position (discipline de groupe, type de scrutin, amendements de repli). Les marges d'erreur et les « données insuffisantes » sont visibles dans les résultats.
7. **Simple d'abord** : comptages, dictionnaires et SQL avant l'apprentissage automatique. Un modèle n'est retenu que s'il fait mieux qu'une règle validée.
8. **Respect des droits et des personnes** : pas de redistribution de textes de presse sous droits ; données d'influenceurs traitées dans le respect du RGPD (comptes publics, finalité, minimisation).

## Sources de données

| Axe | Source | Licence | Statut |
|---|---|---|---|
| Votes (Assemblée) | [Open data AN](https://data.assemblee-nationale.fr) : scrutins, députés, groupes | Licence Ouverte (Etalab) | prototype |
| Votes (Sénat) | Open data du Sénat | à vérifier | à faire |
| Débats | Comptes rendus des séances (open data AN) | Licence Ouverte (Etalab) | à faire |
| Références | NosDéputés.fr (Regards Citoyens), data.gouv.fr, Wikidata | à vérifier | à faire |
| Presse | Flux RSS (titres, chapôs, URL) ; accès documentaire éventuel (Europresse via bibliothèque, Gallica) | métadonnées uniquement | à faire |
| Médias | Propriété et financement à partir de sources publiques citées | selon source | à faire |
| Influenceurs | Travaux Data For Good ([ObservatoirePratiqueInfluence](https://github.com/dataforgoodfr/14_ObservatoirePratiqueInfluence)) ; API publiques (Bluesky, YouTube) | selon source | à faire |

Le détail de chaque source (URL, licence, fréquence de mise à jour, limites) sera tenu dans `docs/sources.md`.

## Architecture

```
paroles-actes/
├── ingestion/         # collecte brute -> data/raw, une source = un module
│   ├── votes/         # an_scrutins.py : scrutins publics de l'AN
│   ├── presse/
│   ├── influence/
│   └── common/        # http, reprises, logs, stockage brut
├── analysis/          # prototypes de calcul, à porter ensuite dans dbt
├── dbt/               # transformations SQL : staging -> intermediate -> marts
│   ├── models/
│   └── seeds/         # référentiels : groupes, médias, thèmes, cadres
├── codebooks/         # définitions d'annotation, versionnées
├── tests/           # tests Python (pytest)
├── notebooks/
├── docs/
│   ├── methodologie/  # une fiche par indicateur
│   ├── modeles/       # modèles de fiche indicateur et de description de corpus
│   └── sources.md
├── data/              # non versionné, sauf data/gold/ (jeux de référence annotés)
│   ├── raw/
│   ├── gold/
│   └── warehouse.duckdb
└── pyproject.toml
```

Règle : `raw` → `staging` → `intermediate` → `marts`. Aucun calcul métier dans `staging`.

Stack : Python 3.12+, DuckDB, dbt (dbt-duckdb), `ruff`, `pytest`. NLP plus tard (spaCy, CamemBERT), après des bases de règles validées.

## Installation

Prérequis : Python 3.12+, Git, et GNU make (sous Windows : `winget install ezwinports.make`).

```bash
git clone https://github.com/AMin-dSet/paroles-actes.git
cd paroles-actes
make install        # crée .venv, installe le projet et active pre-commit
```

Sans make : `python -m venv .venv`, puis `.venv\Scripts\pip install -e ".[dev]"` (Windows) ou `.venv/bin/pip install -e ".[dev]"`.

## Utilisation

```bash
make all        # ingestion + dbt build + tests
make ingest     # télécharge les scrutins de la 17e législature (~10 000 scrutins, 1,5 M votes) dans data/warehouse.duckdb
make build      # dbt : seeds, modèles staging, tests de données
make analysis   # prototype : cohésion des groupes et taux d'accord (CSV dans data/out/)
make lint       # ruff
make help       # liste des commandes
```

Pour ne garder que les votes sur l'ensemble d'un texte : `python analysis/accord_groupes.py --ensemble`.

Ces résultats sont **expérimentaux** : la fiche méthodologique n'est pas encore écrite. Une limite déjà visible : près de 9 scrutins sur 10 portent sur des amendements, et les taux d'accord changent fortement selon qu'on les inclut ou non.

## Feuille de route

**Phase 0 : fondations**
- [x] `pyproject.toml`, `ruff`, `pre-commit`, `Makefile`
- [x] dbt + DuckDB opérationnels (modèles staging des votes AN, tests de données)
- [x] `docs/sources.md`, modèles de fiche indicateur et de description de corpus (`docs/modeles/`)

**Phase 1 : quick wins**
- [ ] Votes AN : cohésion des groupes (indice de Rice) et proximité entre groupes, par type de scrutin, avec un premier graphique
- [ ] Presse : collecte hebdomadaire de flux RSS d'une liste de médias, dédoublonnage
- [ ] Fiches média v0 : propriété et financement de 15 à 20 médias, sources citées
- [ ] Premier graphique presse : fréquence de termes d'un thème par média et par semaine

**Phase 2 : jeu de référence et langage**
- [ ] Codebook et jeu de référence double-codé (énoncé engageant ou creux, mécanique peur → solution, dissociation parole / acte)
- [ ] Ingestion des comptes rendus de débats et attribution aux personnes
- [ ] Scaling des votes par thème (SVD, puis W-NOMINATE)

**Phase 3 : cadres, circulation, structure des médias**
- [ ] Lexiques de cadres sur quelques thèmes, construits avec des sources de tous les camps
- [ ] Reprise entre médias, concentration des invités
- [ ] Tests des liens entre structure des médias et traitement de l'information

**Phase 4 : écart parole / acte et produit**
- [ ] Indicateur d'écart parole / vote sur quelques thèmes
- [ ] Intégration des données influenceurs
- [ ] Fiches par personne et par parti, interface publique, méthodologie en ligne

## Contribuer

Les contributions sont bienvenues, en particulier sur la méthodologie et les sources. Merci d'ouvrir une *issue* avant tout changement important, et de respecter les principes ci-dessus. Code et commentaires en anglais, documentation utilisateur en français.

## Licence

À définir (par exemple MIT pour le code, CC BY pour la documentation et les jeux de données dérivés).
