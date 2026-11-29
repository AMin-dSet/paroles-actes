# Paroles & Actes
 
Outil open source pour confronter ce que disent les acteurs politiques français (presse, débats, réseaux sociaux) à ce qu'ils font (votes, amendements, alliances), afin de mesurer la **cohérence** de leurs positions dans le temps.
 
> Statut : projet en démarrage. Rien n'est encore stable.
 
## Objectifs
 
- Établir pour chaque acteur (personne, groupe parlementaire, parti) un **profil de positions** par sujet, à partir de faits vérifiables.
- Mesurer l'**écart entre discours et actes** et l'**évolution** des positions dans le temps.
- Cartographier les **alliances réelles** (votes communs, cosignatures d'amendements) face aux alliances affichées.
- Repérer les **éléments de langage** partagés et leur circulation (parlement → presse → réseaux).
## Principes méthodologiques
 
Ces principes valent autant que le code. Toute contribution doit les respecter.
 
1. **Symétrie** : les mêmes métriques, les mêmes seuils et les mêmes sources s'appliquent à tous les partis et à toutes les personnes.
2. **Descriptif, pas accusatoire** : l'outil mesure des écarts, il ne qualifie pas d'intentions. Une incohérence apparente n'est ni un mensonge ni une preuve de mauvaise foi (évolution de position légitime, vote tactique, texte aux contenus multiples).
3. **Traçabilité** : chaque indicateur renvoie à ses sources (scrutin, compte rendu, article, URL, date).
4. **Reproductibilité** : méthodes documentées dans `docs/`, transformations versionnées (dbt), paramètres explicites.
5. **Limites affichées** : un vote n'est pas une position (discipline de groupe, votes bloqués, amendements de repli). Ces limites sont documentées et visibles dans les résultats.
6. **Respect des droits et des personnes** : pas de redistribution de textes de presse sous droits ; données d'influenceurs traitées dans le respect du RGPD (finalité, minimisation).
## Sources de données
 
| Axe | Source | Statut |
|---|---|---|
| Votes (Assemblée) | Open data de l'Assemblée nationale (scrutins, députés, groupes, amendements) | à faire |
| Votes (Sénat) | Open data du Sénat | à faire |
| Débats | Comptes rendus des séances (open data AN) | à faire |
| Références | data.gouv.fr, Regards Citoyens / NosDéputés.fr, Wikidata | à faire |
| Presse | Flux RSS (titres, chapôs, URL) ; accès documentaire éventuel (Europresse via bibliothèque) | à faire |
| Influenceurs | Travaux Data For Good (ObservatoirePratiqueInfluence) ; API publiques (Bluesky, YouTube) | à faire |
 
## Architecture
 
```
paroles-actes/
├── ingestion/     # scripts Python : collecte brute -> data/raw
├── dbt/           # transformations SQL
│   ├── models/
│   │   ├── staging/   # nettoyage 1:1 des sources
│   │   ├── intermediate/
│   │   └── marts/     # dim_acteur, dim_sujet, fct_vote, fct_prise_de_parole...
│   └── seeds/     # référentiels (groupes, sujets)
├── nlp/           # citations, thèmes, éléments de langage, embeddings
├── docs/          # méthode, sources, limites, décisions
├── data/          # non versionné (voir .gitignore)
└── README.md
```
 
Stack : Python, SQL, dbt (base locale type DuckDB au départ).
 
## Feuille de route
 
**Phase 1 : quick wins**
- [ ] Importer les scrutins de l'Assemblée et construire la matrice députés × scrutins
- [ ] Calculer proximité entre groupes, cohésion interne, dissidents
- [ ] Collecteur RSS quotidien de la presse (stockage SQLite/DuckDB, dédoublonnage)
- [ ] Vocabulaire distinctif par groupe à partir des débats (TF-IDF / log-odds)
**Phase 2 : discours**
- [ ] Détection de citations et attribution aux acteurs dans la presse
- [ ] Détection d'éléments de langage (similarité lexicale puis sémantique)
- [ ] Classification thématique des scrutins, amendements et prises de parole
**Phase 3 : cohérence**
- [ ] Profil de positions par acteur et par sujet
- [ ] Mesure de l'écart discours / actes et de l'évolution dans le temps
- [ ] Graphe des alliances (votes communs, cosignatures)
**Phase 4 : influence**
- [ ] Intégration des influenceurs et de la circulation des éléments de langage
- [ ] Interface de consultation (Streamlit / Observable)
## Installation (à compléter)
 
```bash
git clone https://github.com/AMin-dSet/paroles-actes.git
cd paroles-actes
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```
 
## Contribuer
 
Les contributions sont bienvenues, en particulier sur la méthodologie et les sources. Merci d'ouvrir une *issue* avant tout changement important, et de respecter les principes ci-dessus.
 
## Licence
 
À définir (par exemple MIT pour le code, CC BY pour la documentation et les jeux de données dérivés).
 