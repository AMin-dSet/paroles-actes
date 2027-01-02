# Paroles & Actes

Outil open source pour confronter ce que disent les acteurs politiques français (presse, débats, réseaux sociaux) à ce qu'ils font (votes, amendements, alliances), afin de mesurer la **cohérence** de leurs positions dans le temps.

> Statut : projet en démarrage. Rien n'est encore stable. Premier module disponible, à titre expérimental : cohésion des groupes et accord entre groupes dans les votes de l'Assemblée nationale.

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
8. **Pas de verdict** : pas de note globale de « cohérence » par acteur, pas de classement ni de palmarès. Un chiffre unique publié devient vite un jugement (voir Patrick Champagne, *Faire l'opinion*). Les résultats sont présentés en comparaisons et distributions, avec leur incertitude, et chaque fiche indicateur anticipe la façon dont ils pourraient être repris.
9. **Actes enregistrés, pas opinions sondées** : l'outil confronte des prises de position publiques à des actes vérifiables (votes, amendements). Les sondages ne servent jamais d'étalon de « ce que pensent les Français » ; ils peuvent être étudiés comme objets (qui les commande, avec quelles questions, comment la presse les titre).
10. **Respect des droits et des personnes** : pas de redistribution de textes de presse sous droits ; données d'influenceurs traitées dans le respect du RGPD (comptes publics, finalité, minimisation).

## Sources de données

| Axe | Source | Licence | Statut |
|---|---|---|---|
| Votes (Assemblée) | [Open data AN](https://data.assemblee-nationale.fr) : scrutins, députés, groupes | Licence Ouverte (Etalab) | expérimental |
| Votes (Sénat) | Open data du Sénat | à vérifier | à faire |
| Débats | Comptes rendus des séances (open data AN), texte intégral | Licence Ouverte (Etalab) | chargé (17e législature) |
| Discours de l'exécutif | Métadonnées des discours publics de vie-publique.fr (DILA) ; textes non collectés | Licence Ouverte v2.0 | chargé (métadonnées) |
| Références | NosDéputés.fr (Regards Citoyens), data.gouv.fr, Wikidata | à vérifier | à faire |
| Presse | Flux RSS (titres, chapôs, URL) ; accès documentaire éventuel (Europresse via bibliothèque, Gallica) | métadonnées uniquement | à faire |
| Médias | Propriété et financement à partir de sources publiques citées | selon source | à faire |
| Influence | Chaînes YouTube (API officielle) ; Bluesky ensuite. Méthode inspirée de l'[Observatoire des pratiques de l'influence](https://github.com/dataforgoodfr/14_ObservatoirePratiqueInfluence) (Data For Good) | conditions des API | expérimental (YouTube) |

Le détail de chaque source (URL, licence, fréquence de mise à jour, limites) sera tenu dans `docs/sources.md`.

## Architecture

```
paroles-actes/
├── ingestion/         # collecte brute -> data/raw, une source = un module
│   ├── votes/         # an_scrutins.py : scrutins publics de l'AN
│   ├── presse/
│   ├── influence/
│   └── common/        # http, reprises, logs, stockage brut
├── analysis/          # figures (HTML) et données du site, produites à partir des marts dbt
├── site/              # page du site local (HTML, CSS, JS sans dépendance)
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
make presse     # collecte des flux RSS des médias (titres, résumés, liens)
make flux       # vérifie les sites candidats : signaux juridiques et flux RSS (rapport dans data/out)
make bluesky    # posts publics des comptes Bluesky suivis (dbt/seeds/comptes_bluesky.csv)
make comptes-bluesky  # comptes candidats depuis Wikidata, vérifiés sur l'API publique (data/out)
make figures    # figures HTML dans data/out : accord entre groupes, chronologie des thèmes, invités YouTube, évolution des positions
make lois       # lois publiées, dossiers législatifs et résumés (Assemblée, Légifrance, Journal officiel, vie-publique.fr)
make images     # portraits des élus et logos des partis sous licence libre (Wikimedia Commons)
make site       # site local : thèmes (médias, groupes, personnalités), lois (parcours, votes), élus et partis (fresque, votes, propositions, positions par thème), et un même sujet suivi de loi en loi (data/out/site/index.html)
make explore    # parcourir les tables dans l'interface web de DuckDB (http://localhost:4213)
make graphe     # graphe du code pour l'assistant (graphify), dépendances dbt comprises
make lint       # ruff
make help       # liste des commandes
```

Graphe du code (facultatif, pour les assistants de code) : `uv tool install "graphifyy[sql]==0.9.133"`, puis `make graphe`. Tout reste en local, sans LLM. Sous Windows, `winget install BurntSushi.ripgrep.MSVC` permet à `graphify callers` de revérifier ses résultats.

Mise à jour automatique (Windows, 3 min après l’ouverture de session puis toutes les 12 h) : `powershell -ExecutionPolicy Bypass -File scripts/planifier_mise_a_jour.ps1` enregistre la tâche. Elle lance `ingestion/mise_a_jour.py` : flux RSS, discours de l’exécutif, débats, votes et dossiers de l’Assemblée, lois publiées et leurs résumés quand ils ont du nouveau, portraits et logos une fois par semaine, puis `dbt build` et le site. Dans les archives de l’Assemblée, seuls les fichiers nouveaux ou modifiés sont téléchargés. Journal dans `data/logs/mise_a_jour_<date>.log`. Pour la lancer à la main : `make maj`. Ne pas lancer d’autre commande qui écrit dans la base pendant ce temps.

Comptages Media Cloud (clé `MEDIACLOUD_API_KEY` dans `.env`, modèle `.env.example`) :

```bash
.venv/Scripts/python ingestion/presse/mediacloud.py --expression "Assemblée nationale" --debut 2025-12-01 --fin 2026-11-30
```

Les indicateurs de vote sont dans les tables `mart_vote_cohesion_groupe` et `mart_vote_accord_groupes` de `data/warehouse.duckdb`. Ils sont **expérimentaux** : lire d'abord leur fiche, [docs/methodologie/cohesion_accord_groupes.md](docs/methodologie/cohesion_accord_groupes.md) (définitions, validation, limites). Exemple de limite : près de 8 scrutins sur 10 portent sur des amendements, et l'accord entre deux groupes peut passer de 46 % sur les amendements à 73 % sur les votes d'ensemble d'un texte.

## Feuille de route

**Phase 0 : fondations**
- [x] `pyproject.toml`, `ruff`, `pre-commit`, `Makefile`
- [x] dbt + DuckDB opérationnels (modèles staging des votes AN, tests de données)
- [x] `docs/sources.md`, modèles de fiche indicateur et de description de corpus (`docs/modeles/`)

**Phase 1 : quick wins**
- [x] Votes AN : cohésion des groupes (indice de Rice) et accord entre groupes, par type de scrutin, avec un premier graphique (expérimental, relecture humaine du typage à faire)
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
