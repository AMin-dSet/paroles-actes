# Mentions de personnalités politiques dans les médias

Statut : **exploratoire** (prototype du 2026-12-03). Version 0.1.

## Question

Qui est cité, dans quels médias, et à quelle fréquence ? C'est une mesure de
**visibilité**, pas de temps de parole ni d'opinion.

## Données

- **Personnes** (`int_personnes`) :
  - les 1 131 personnes de l'export AMO20 de l'Assemblée nationale : députés, sénateurs et membres du gouvernement de la 17e législature, anciens compris ;
  - plus une liste manuelle provisoire de 19 responsables hors Parlement (`dbt/seeds/personnalites_hors_parlement.csv`) : chefs de parti, députés européens, élus locaux. Elle a été choisie pour couvrir tous les bords et sera remplacée par une requête Wikidata.
- **Textes** (`stg_presse__articles`) : titres et résumés des flux RSS des médias collectés, voir [docs/sources.md](../sources.md).

## Méthode

- Recherche du **nom complet** (« Prénom Nom »), sans tenir compte des majuscules ni des accents, avec des limites de mots (`int_presse__mentions`).
- Une ligne par article et par personne citée, avec l'indicateur `dans_titre`.
- Normalisation commune aux noms et aux textes : macro `normaliser_texte` (minuscules, accents retirés, apostrophes et espaces unifiées).

## Validation (2026-12-03, 1 007 articles de 14 médias sur 3 jours)

- **Précision** : sur 40 mentions tirées au hasard, aucun faux positif constaté (relecture par Claude, à refaire par une personne).
- **Rappel** : selon la personnalité, entre 10 et 50 % des titres qui la citent ne donnent que son nom de famille, et ne sont donc pas détectés. Par exemple, 9 titres sur 18 pour Bardella, 21 sur 45 pour Mélenchon, 13 sur 50 pour Macron. Pour les responsables très connus, le nombre de mentions est donc **sous-estimé**.
- Homonymes : deux personnes de la liste avec le même nom complet seraient confondues. Un test dbt (`unique` sur `nom_recherche`, en avertissement) les signale ; il n'y en a aucune à ce jour. Un homonyme extérieur à la liste (personne non politique) reste possible.

## Limites

- **Les résumés ne sont pas comparables entre médias.** LCP publie l'article entier dans son flux (4 700 caractères en moyenne, contre 150 à 900 ailleurs) : 4,4 mentions par article contre 0,1 à 1 pour les autres. On ne compare donc les médias que sur les **mentions dans les titres**, rapportées au nombre d'articles.
- Corpus RSS déséquilibré : 14 médias sur 29, plusieurs titres de droite absents (oppositions à la fouille de textes), flux de périmètres différents (politique, une, tout).
- Être cité ne veut pas dire être invité ni s'exprimer : critique, sujet d'enquête et interview sont comptés pareil.
- Effet d'agenda : quelques jours de collecte reflètent l'actualité de ces jours-là (campagne présidentielle 2027, budget).
- La liste des personnes détermine ce qu'on peut trouver. Les personnes hors AMO20 et hors liste manuelle sont invisibles.

## Pistes

1. Alias validés à la main pour les responsables les plus cités (« Mélenchon », « Bardella »), dans un seed versionné, pour améliorer le rappel sans créer de faux positifs.
2. Liste hors Parlement tirée de Wikidata (dirigeants de partis, députés européens français, maires de grandes villes).
3. Mêmes noms dans Media Cloud (comptages par média et par semaine, avec dénominateur) pour couvrir les médias exclus du RSS et une période longue.

## Historique

- 0.1 (2026-12-03) : prototype ; nom complet seulement ; validation sur 3 jours de RSS.
