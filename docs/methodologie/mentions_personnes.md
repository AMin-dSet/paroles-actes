# Mentions de personnalités politiques dans les médias

Statut : **exploratoire** (prototype du 2026-12-03). Version 0.3.

## Question

Qui est cité, dans quels médias, et à quelle fréquence ? C'est une mesure de
**visibilité**, pas de temps de parole ni d'opinion.

## Données

- **Personnes** (`int_personnes`) :
  - les 1 131 personnes de l'export AMO20 de l'Assemblée nationale : députés, sénateurs et membres du gouvernement de la 17e législature, anciens compris ;
  - plus une liste manuelle provisoire de 24 responsables hors Parlement (`dbt/seeds/personnalites_hors_parlement.csv`) : chefs de parti, députés européens, élus locaux. Elle a été choisie pour couvrir tous les bords et sera remplacée par une requête Wikidata.
- **Textes** (`stg_presse__articles`) : titres et résumés des flux RSS des médias collectés, voir [docs/sources.md](../sources.md).
- **Vidéos YouTube** (`stg_youtube__videos`, depuis la version 0.3) : titres et descriptions des vidéos des chaînes suivies, voir [corpus/chaines_youtube.md](corpus/chaines_youtube.md). Mêmes règles, modèle `int_youtube__mentions`.

## Méthode

- Recherche du **nom complet** (« Prénom Nom »), sans tenir compte des majuscules ni des accents, avec des limites de mots (`int_presse__mentions`).
- Pour 36 responsables très cités, recherche aussi du **nom de famille seul** (`dbt/seeds/alias_personnes.csv`, relu à la main). Un alias n'est accepté que s'il n'est ni le nom ni le prénom d'une autre personne de la liste (test `assert_alias_not_shared`) et s'il ne désigne pas souvent autre chose. Exclus pour cette raison : Retailleau, Roussel, Faure, Rousseau, Cazeneuve, Bellamy (homonymes dans la liste), Hollande (le pays), Borne (mot courant), Aubry (Martine Aubry), Lombard, Nuñez. « Le Pen » peut aussi désigner Jean-Marie Le Pen dans un contexte historique.
- Colonnes `nom_complet_trouve` et `alias_trouve` : on sait toujours comment la mention a été trouvée.
- Une ligne par article et par personne citée, avec l'indicateur `dans_titre`.
- Normalisation commune aux noms et aux textes : macro `normaliser_texte` (minuscules, accents retirés, apostrophes et espaces unifiées).

## Validation (2026-12-03, 1 007 articles de 14 médias sur 3 jours)

- **Précision** : sur 40 mentions tirées au hasard, aucun faux positif constaté (relecture par Claude, à refaire par une personne).
- **Rappel** : avec le nom complet seul, entre 10 et 50 % des titres citant une personnalité connue étaient manqués (9 titres sur 18 pour Bardella, 21 sur 45 pour Mélenchon). Avec les alias (version 0.2), tous les titres contenant « Bardella » ou « Mélenchon » sont détectés. Les responsables sans alias (homonymes, noms courants) restent sous-estimés quand ils sont cités par leur seul nom.
- Effet de la liste : David Lisnard, ajouté en version 0.2, est d'emblée le deuxième plus cité (84 articles sur 3 jours). Une personne absente de la liste est invisible.
- Homonymes : deux personnes de la liste avec le même nom complet seraient confondues. Un test dbt (`unique` sur `nom_recherche`, en avertissement) les signale ; au 2026-12-05, il signale deux doublons qui sont la même personne sous deux identifiants de l’Assemblée (Marie-Pierre de La Gontrie, Stéphane Séjourné), pas des homonymes. Un homonyme extérieur à la liste (personne non politique) reste possible.

## Validation YouTube (2026-12-03, 8 838 vidéos de 10 chaînes depuis le 2024-06-09)

- **Volume** : 1 529 vidéos citent au moins une personnalité, dont 1 121 dans leur titre (1 267 mentions dans les titres). Fortes différences entre chaînes : de 2 titres sur 717 (Le Dessous des Cartes, géopolitique) à 460 sur 1 796 (Le Monde Moderne).
- **Précision** : sur 40 mentions dans les titres et 20 mentions dans les seules descriptions, tirées au hasard (graine 7), aucun faux positif constaté (relecture par Claude, à refaire par une personne). Radio Nova, chaîne surtout musicale, a de vraies chroniques politiques (« La riposte », « Personnage principal », « La grosse semaine »).
- **Rappel** : non mesuré. Les graphies fautives (« Bruno Lemaire ») et les surnoms ou prénoms seuls (« Manu », « Jordan ») échappent aux règles.
- **Extension à 80 chaînes** (même jour, 57 556 vidéos) : 18 317 vidéos citent une personnalité, dont 11 050 dans leur titre. Sur 40 mentions dans les titres tirées au hasard parmi les nouvelles chaînes (graine 11, hors mentions de soi), aucun faux positif constaté.
- **Mentions de soi** : une personnalité qui se nomme sur sa propre chaîne (1 571 mentions dans les titres) n'est pas « citée » au même sens. `mention_de_soi` les marque (chaîne rattachée à la personne par `personne_id` dans `chaines_youtube`). Non marqués : un parti qui cite son dirigeant, l'Élysée qui cite le Président.
- **Mots-dièse** : `#macron` ou `#bayrou` dans un titre comptent comme une mention, ce qui est voulu (le nom est affiché au public).
- **Descriptions** : longues, avec crédits, liens, listes d'invités et souvent des chapitres horodatés (« 57:15 Darmanin saisit le CSM… »). On ne compare les chaînes que sur `dans_titre`, comme pour les résumés de presse.

## Limites

- **Les résumés ne sont pas comparables entre médias.** LCP publie l'article entier dans son flux (conservé tel quel, décision du 2026-12-03) (4 700 caractères en moyenne, contre 150 à 900 ailleurs) : 4,4 mentions par article contre 0,1 à 1 pour les autres. On ne compare donc les médias que sur les **mentions dans les titres**, rapportées au nombre d'articles.
- Corpus RSS déséquilibré : 14 médias sur 29, plusieurs titres de droite absents (oppositions à la fouille de textes), flux de périmètres différents (politique, une, tout).
- Être cité ne veut pas dire être invité ni s'exprimer : critique, sujet d'enquête et interview sont comptés pareil.
- Effet d'agenda : quelques jours de collecte reflètent l'actualité de ces jours-là (campagne présidentielle 2027, budget).
- La liste des personnes détermine ce qu'on peut trouver. Les personnes hors AMO20 et hors liste manuelle sont invisibles.

## Pistes

1. Liste hors Parlement tirée de Wikidata (dirigeants de partis, députés européens français, maires de grandes villes).
2. Mêmes noms dans Media Cloud (comptages par média et par semaine, avec dénominateur) pour couvrir les médias exclus du RSS et une période longue.

## Historique

- 0.1 (2026-12-03) : prototype ; nom complet seulement ; validation sur 3 jours de RSS.
- 0.2 (2026-12-03) : alias (nom de famille seul) pour 36 responsables ; Lisnard, Sarkozy, Knafo ajoutés à la liste hors Parlement.
- 0.3 (2026-12-03) : mêmes règles appliquées aux titres et descriptions des vidéos YouTube (`int_youtube__mentions`), avec `mention_de_soi` ; François Asselineau ajouté à la liste hors Parlement.
