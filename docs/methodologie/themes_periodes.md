# Fiche indicateur : l'attention aux grands thèmes dans le temps

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.1 |
| Modèles dbt | `int_corpus_documents`, `int_documents_themes`, `mart_themes_mois`, `mart_themes_an_groupes_trimestre` ; seeds `themes`, `evenements` |
| Figure | `analysis/graph_chronologie.py` → `data/out/chronologie_themes.html` |
| Dernière mise à jour | 2026-12-05 |

## 1. Question

Quand un sujet monte-t-il dans l'espace public, qui en parle (Assemblée, exécutif, chaînes YouTube), et le Parlement s'en saisit-il (débats, textes, votes) ? C'est le socle de la **lecture par période** que suivent toutes les analyses du projet : évolution du climat général, déplacement de la fenêtre d'Overton, éléments de langage.

## 2. Définition

- **Document** : une unité datée d'une source (`int_corpus_documents`) : un paragraphe d'intervention en séance (présidence et interruptions exclues), un texte inscrit à l'ordre du jour, un scrutin (titre et dossier), un document de l'exécutif (titre, thématiques et descripteurs de vie-publique.fr), un titre de vidéo YouTube, un article de presse (titre et résumé).
- **Thème** : liste de motifs sur le texte normalisé (minuscules, sans accents), avec motif d'exclusion facultatif (`dbt/seeds/themes.csv`, 23 thèmes). Mêmes règles pour toutes les sources et tous les acteurs.
- **Part mensuelle** (`mart_themes_mois`) : documents du mois qui mentionnent le thème / documents du mois, par source. Un mois compte si la source y a au moins 30 documents (`min_documents_mois`).
- **Part par groupe** (`mart_themes_an_groupes_trimestre`) : paragraphes d'un groupe (à la date de la séance) qui mentionnent le thème / paragraphes du groupe, par trimestre ; les ministres forment une ligne « Gouvernement ».

Lecture : les sources n'ont ni la même nature ni la même taille (un paragraphe, un titre de vidéo, un scrutin). On compare **la forme et le calendrier** des courbes d'une source à l'autre, pas leurs niveaux. La figure rapporte chaque courbe à son propre maximum.

## 3. Corpus et fenêtres

| Source | Période couverte | Volume |
|---|---|---|
| Séance de l'Assemblée (16e et 17e législatures) | juin 2022 → décembre 2026 | 275 608 paragraphes |
| Textes à l'ordre du jour | juin 2022 → décembre 2026 | 3 698 |
| Scrutins publics | juillet 2022 → décembre 2026 | 14 468 |
| Exécutif (DILA, depuis juin 2022) | juin 2022 → décembre 2026 | 9 393 |
| YouTube (chaînes suivies) | juin 2024 → décembre 2026 | 102 880 |
| Presse RSS | depuis le 1er décembre 2026 | 3 760 |
| Bluesky (120 comptes de parlementaires et de partis, pilote) | surtout 2025 → décembre 2026 | 63 386 posts |

Les mouvements antérieurs à 2024 ne sont visibles que dans la séance et l'exécutif ; la presse sur la durée passera par les comptages Media Cloud. L'archive de la 16e législature contient une séance datée de février 2021 (anomalie de la source), sans effet sur les mois couverts.

## 4. Chronologie des événements

`dbt/seeds/evenements.csv` : 67 événements de février 2022 à novembre 2026 (élections et nominations à Matignon, invasion de l'Ukraine, 7 octobre, émeutes de 2023, loi immigration, Nouvelle-Calédonie, condamnations de Marine Le Pen et de Nicolas Sarkozy, taxe Zucman, budgets par 49.3, dissolution, réforme des retraites de 2023, censure du gouvernement Barnier, chute du gouvernement Bayrou, « Bloquons tout », notations Fitch et S&P, guerres impliquant l'Iran, crise de l'énergie, mobilisation lycéenne et manifestation du 17 octobre 2026, mégabassines, centres de données, pétition contre CNews…).

Règle : **chaque date vient d'un document de nos sources**, jamais de mémoire : scrutin (date du vote), texte débattu (date de séance), discours de l'exécutif (date de prononciation), à défaut titre de vidéo d'information daté ; la colonne `datation` dit lequel, et quand la date est celle de la première trace et non de l'annonce (notations). Deux tests vérifient que chaque thème cité existe et que chaque référence pointe vers un document présent (un texte : inscrit à l'ordre du jour d'une séance ce jour-là ; le lien « source » renvoie au compte rendu de cette séance, `int_evenements`). Toutes les lignes sont « à valider » par une personne.

Exemple de correction apportée par les données : Fitch a abaissé la note de la France à **A+** (et non AA+) mi-septembre 2025 ; S&P a fait de même le 17 octobre 2025.

## 5. Validation (version 0.1)

- **Précision des motifs** : relecture de 92 extraits tirés au hasard (4 par thème, séance, scrutins, exécutif, YouTube). Faux positifs repérés et corrigés en version 0.1 : « électricité » et « carburant » seuls (métaphores, Gaza), « insécurité alimentaire », « mesure de justice » au sens d'équité, médias de diffusion cités dans les titres de l'exécutif (« interview à CNews »). Relecture par Claude, à refaire par une personne sur un nouvel échantillon.
- **Rappel** : non mesuré. Un document qui traite d'un thème sans en employer les mots n'est pas compté.
- **Cohérence avec la chronologie** : les pics tombent sur les événements datés indépendamment (retraites début 2023 en séance et dans l'exécutif ; dette à l'automne 2025 ; Iran en juin 2025 et mars 2026 ; énergie à l'hiver 2022-2023 et en mars 2026 ; éducation en octobre 2026).

## 6. Limites et biais connus

- Un thème cité n'est pas un thème traité : les interviews de l'exécutif balayent souvent plusieurs sujets, et un paragraphe peut évoquer un sujet en passant.
- Les listes de mots sont des choix : elles portent le vocabulaire de certains camps plus que d'autres (« submersion migratoire » contre « exilés », par exemple). Le suivi des expressions propres à chaque groupe (fenêtre d'Overton) est l'étape suivante.
- La taille des sources varie dans le temps (sessions parlementaires, rythme de publication des chaînes) : la part corrige le volume, pas la composition.
- YouTube : corpus de chaînes choisi (voir [corpus/chaines_youtube.md](corpus/chaines_youtube.md)) ; la courbe décrit ces chaînes, pas « YouTube ».
- Bluesky : comptes très majoritairement de gauche et écologistes, aucun compte RN (voir [corpus/comptes_bluesky.md](corpus/comptes_bluesky.md)) ; la courbe décrit l'agenda de ces comptes, pas celui de la classe politique. Les posts importés d'autres réseaux gardent leur date d'origine (`importe_probable`).
- Calcul lent (environ 8 minutes) : chaque document est confronté aux 23 motifs. À optimiser par un préfiltre.

## 7. Lecture recommandée

« Le thème X a occupé jusqu'à N % des interventions en séance au mois M, contre P % dans les documents de l'exécutif », avec la période et la source ; ne jamais résumer une période entière par un total.

Pour comparer les acteurs entre eux sur un thème (médias, groupes, personnes), voir [comparaison_acteurs.md](comparaison_acteurs.md).

## 8. Effets de publication et rétroaction

- Risque de lire un pic comme « l'Assemblée a réagi à … » : la coïncidence n'est pas la causalité ; l'agenda parlementaire est aussi fixé par le gouvernement et les niches des groupes.
- Les listes de mots et la chronologie sont des choix publiés et révisables : toute modification est datée dans l'historique.

## 9. Historique

| Version | Date | Changement |
|---|---|---|
| 0.1 | 2026-12-05 | 23 thèmes, 21 événements, 16e et 17e législatures ; motifs énergie, sécurité, justice et médias resserrés après relecture. |
