# Fiche : évolution des positions

| Champ | Valeur |
|---|---|
| Statut | **expérimental** (codage par l'assistant, à relire) |
| Version | 0.1 (pilote : reconnaissance faciale et vidéosurveillance algorithmique) |
| Modèles dbt | `int_positions`, `int_positions__candidats`, `mart_positions__changements`, `mart_positions__attention_mois` |
| Seeds | `positions_propositions`, `positions_motifs`, `positions_paroles`, `positions_scrutins` |
| Figure | `analysis/graph_positions.py` (`make figures`) → `data/out/positions_reconnaissance_faciale.html` |
| Codebook | [codebooks/reconnaissance_faciale.md](../../codebooks/reconnaissance_faciale.md) |
| Dernière mise à jour | 2026-12-05 |

## 1. Question

Qui a changé de position sur une question précise, quand, et dans quel contexte (fonction occupée, groupe, événements, attention au sujet) ? Le but est de relire ces changements sur la fresque des thèmes et des événements ([themes_periodes.md](themes_periodes.md)).

## 2. Définition

- **Proposition** : une mesure précise, formulée de sorte qu'on puisse être pour ou contre. Ce n'est pas un mot-clé. Le pilote en distingue trois que le débat confond : la reconnaissance faciale en temps réel dans l'espace public, la reconnaissance faciale sur images enregistrées, la vidéosurveillance algorithmique sans identification.
- **Prise de position** : une personne, une proposition, un jour, une position (`pour`, `contre`, `sous_conditions`, `ambigu`, plus `abstention` pour les votes), une source. Elle vient de deux voies :
  - **paroles** : énoncés codés avec citation exacte (`positions_paroles`) ;
  - **votes** : scrutins rattachés à la proposition, avec la position que donne chaque sens de vote (`positions_scrutins`). Voter la suppression d'un article qui instaure la mesure compte comme « contre ».
- **Fonction à la date** : calculée, jamais saisie. Pour un membre du gouvernement, c'est son titre dans les documents de vie-publique.fr des 120 jours précédents ; pour un député, son siège et son groupe ce jour-là.
- **Changement de position** : une position différente de la précédente pour la même personne et la même proposition, les positions `ambigu` étant écartées.
  - `revirement` : passage de pour à contre ou l'inverse ;
  - `inflechissement` : tout autre changement (vers ou depuis « sous conditions » ou « abstention »).
  - Chaque changement est donné avec ses deux côtés en regard et les événements de la chronologie entre les deux. Il porte aussi des drapeaux : `changement_groupe`, `changement_fonction` (entrée ou sortie du gouvernement, changement de portefeuille), `meme_sequence` (moins de 7 jours d'écart), `par_delegation`.

## 3. Corpus

- **Paroles** : interventions en séance de l'Assemblée nationale (16e et 17e législatures). Les passages à coder sont repérés dans toutes les sources du corpus commun (séance, exécutif, YouTube, presse), par les motifs de `positions_motifs`. On peut exiger un contexte dans le même document : par exemple, « traitement algorithmique » ne compte que si le même paragraphe parle de vidéo, d'image ou de caméra.
- **Votes** : 7 scrutins rattachés pour le pilote, de mars 2023 à juillet 2026 :
  - loi JO 2024, article 7 et sa suppression ;
  - sûreté dans les transports, amendement rappelant l'interdiction de la reconnaissance faciale ;
  - loi JO 2030, article 35 et sa suppression ;
  - protection des commerçants, suppression de l'article premier ;
  - texte sur l'ordre public, rétablissement de l'article 19.

  Les votes sur l'ensemble d'un texte ne sont pas rattachés : un texte contient bien d'autres mesures.
- **Absents** : le Sénat, les interviews de radio et de télévision, et le texte intégral des discours de l'exécutif (vie-publique.fr ne fournit que les métadonnées). Par exemple, les déclarations de Gérald Darmanin sur la reconnaissance faciale en 2022 (audition au Sénat) et en 2025 (RTL) restent à saisir avec leur URL.

## 4. Paramètres

- `meme_sequence` : 7 jours. En deçà, les deux positions appartiennent presque toujours au même débat : un vote sur la suppression puis sur l'article, ou une déclaration puis un vote.
- Fonction gouvernementale : titre le plus récent dans vie-publique.fr sur 120 jours.

## 5. Validation (v0.1)

- **Citations** : un test dbt (`assert_positions_citations_exactes`) vérifie que chaque citation figure mot pour mot dans le paragraphe cité, au jour et dans la bouche de l'orateur indiqués.
- **Rattachement des scrutins** : vérifié sur le titre du scrutin et le compte rendu de la présentation de l'amendement (par exemple, l'article premier de la loi sur les commerçants porte bien sur la vidéosurveillance algorithmique contre le vol en magasin).
- **Rappel des motifs** : 40 des 41 paragraphes codés sont détectés. Le paragraphe manqué parle de « traitement algorithmique » sans mentionner la vidéo.
- **Fonctions** : contrôlées sur les ministres du pilote. Gérald Darmanin : « Ministre de l'intérieur et des outre-mer » en 2023-2024. Laurent Nuñez : « Ministre de l'intérieur » en 2026. Marina Ferrari : « Secrétaire d'État, chargée du numérique » en 2024, puis ministre des sports en 2025.
- **À faire** : relecture du codage par deux personnes de sensibilités différentes, puis accord inter-codeurs.

## 6. Limites et biais connus

- **Le codage est un jugement.** Une garantie (« il n'y aura pas de reconnaissance faciale ») est codée comme position « contre » : c'est la règle du codebook, discutable.
- **Une proposition peut couvrir plusieurs usages** (la vidéosurveillance algorithmique pour les grands événements ou pour les commerces). Un changement détecté peut donc refléter un changement d'usage visé plutôt que d'opinion.
- **Un vote n'est pas une opinion.** On peut voter par discipline de groupe, par délégation, par tactique (rejeter un amendement d'un adversaire), ou contre un texte pour son véhicule (« vous utilisez les JO pour faire passer la VSA »).
- **Les ministres ne votent pas** : leurs positions ne viennent que de leurs déclarations.
- **L'échantillon des déclarations codées est partiel** (42 sur 422 passages candidats) : l'absence de changement ne prouve rien.

## 7. Lecture recommandée

Montrer des cas, sources côte à côte, jamais un score. Formuler : « X a déclaré … (date, fonction) ; X a voté … (date, scrutin) ». Ne pas écrire « X a retourné sa veste ». Toujours afficher la fonction et le groupe des deux côtés, ainsi que les événements entre les deux.

**Cas à vérifier avant toute lecture.** Le 2 février 2026, Julien Rancoule (RN) dit « nous étions contre l'article 35 » de la loi JO 2030. Pourtant, le 17 décembre 2025, 22 députés RN votent pour cet article en séance (scrutin VTANR5L17V4813), lui compris. L'écart peut venir d'un autre stade de la procédure (commission, commission mixte paritaire) absent de nos données.

## 8. Effets de publication et rétroaction

Un tableau de « girouettes » serait repris comme un classement et inciterait les acteurs à ne plus rien dire de précis. D'où les règles du module :
- pas de score ni de classement ;
- des cas sourcés, avec le contexte ;
- les changements d'avis présentés comme normaux en démocratie (nouvelles informations, évaluation d'une expérimentation, changement de fonction).

## 9. Historique

| Version | Date | Changement |
|---|---|---|
| 0.1 | 2026-12-05 | Pilote reconnaissance faciale : 3 propositions, 42 déclarations codées, 7 scrutins, figure |
