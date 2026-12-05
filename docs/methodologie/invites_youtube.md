# Fiche indicateur : invités politiques des chaînes YouTube

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.1 |
| Modèles dbt | `int_youtube__invites`, `mart_youtube_invites_famille` |
| Figure | `analysis/graph_invites.py` → `data/out/invites_youtube.html` |
| Évaluation | `analysis/evaluer_invites.py`, échantillon `data/gold/youtube_invites_echantillon.csv` |
| Dernière mise à jour | 2026-12-03 |

## 1. Question

Sur une chaîne de média ou de créateur, à quelles familles politiques appartiennent les personnalités à qui l'on donne la parole (invitées) ou dont on relaie la parole ? C'est une mesure du **pluralisme effectif des intervenants politiques** d'une chaîne, pas de sa ligne éditoriale ni du ton employé.

## 2. Définition

- **Apparition** : un couple (vidéo, personne) où une personnalité de `int_personnes` est nommée dans le titre ou la description d'une vidéo, et où une règle (§ 4) indique qu'elle **parle** dans la vidéo. Les mentions de soi (chaîne d'une personnalité) sont exclues.
- **Part d'une famille dans une chaîne** : apparitions des personnes de cette famille / toutes les apparitions détectées sur la chaîne.
- **Famille** : groupe parlementaire de la personne (Assemblée ou Sénat), ou son parti pour les non-inscrits et les personnes hors Parlement, rattaché au parti principal du groupe par le seed `familles_politiques`. Deux partis distincts ne sont jamais fusionnés.

Lecture : une part élevée veut dire que, parmi les intervenants politiques **repérés** sur la chaîne, cette famille revient souvent. Une ligne se lit seule.

## 3. Corpus

Chaînes `media` et `createur` du seed `chaines_youtube` ([description du corpus](corpus/chaines_youtube.md)), vidéos publiées depuis le 2024-06-09. Les chaînes de personnalités, de partis et de l'Élysée sont exclues : elles relèvent d'une autre question (qui une personnalité met-elle en avant sur sa propre chaîne ?). Au 2026-12-03 : 14 852 mentions candidates sur ces chaînes, dont 484 apparitions détectées.

## 4. Paramètres et règles

Texte lu : titre complet et 300 premiers caractères de la description, normalisés (`normaliser_texte`). Une mention devient une apparition si l'une de ces règles s'applique (la première qui s'applique est gardée dans `signal`) :

1. `citation` : le nom suit immédiatement un guillemet fermant, en position de signature (« … » Nom ; "…" - Nom ; « … » Nom, députée LFI). Un nom qui ouvre une proposition (« … » : Macron rembarré) ne compte pas, ni un nom placé après un guillemet ouvrant.
2. `fin_titre` : le nom clôt le titre après un séparateur entouré d'espaces (« … - Nom »).
3. `formule_titre` : « entretien / débat / émission… avec Nom », « invité : Nom », « reçoit Nom », « - avec Nom », « avec Nom » en fin de titre ou en tête d'une liste.
4. `debut_description` : la description commence par le nom complet suivi d'une fonction (« Nom, député… », « Nom : président… »).
5. `formule_description` : « nous recevons / accueillons Nom », « reçoit Nom », « invité : Nom », ou « Nom … sera notre invité / sera avec nous / est l'invité ».

Le nom ne compte pas s'il est suivi d'un trait d'union (« Vallaud » dans « Vallaud-Belkacem »).

Seuil d'affichage : une chaîne n'est lue que si elle a au moins 20 apparitions détectées (`min_invites_chaine`, variable dbt) ; en dessous, elle est marquée « données insuffisantes ».

## 5. Validation

Annotation manuelle de couples (vidéo, personne) en trois rôles : **invité** (la chaîne produit l'entretien, la matinale ou le reportage avec la personne), **extrait** (la parole de la personne est relayée depuis ailleurs), **cité** (on parle d'elle) ; « incertain » quand le titre et le début de la description ne suffisent pas. Annotation par Claude, **à refaire par une personne** (colonne `relu_par_humain`).

- **Jeu de mise au point** (120 couples, 60 prédits « parle », 60 prédits « cité ») : a servi à écrire et corriger les règles. Ses chiffres sont optimistes et ne sont pas publiés comme validation.
- **Jeu de validation** (80 couples, 40 + 40, tiré après avoir figé les règles, sans recoupement) :

| Positif | Précision (règles figées) | Précision après la dernière correction | Rappel estimé |
|---|---|---|---|
| parole (invité ou extrait) | 0,82 (32 / 39) | 0,94 (32 / 34) | ≈ 0,25 |
| invité seul | 0,74 (29 / 39) | 0,85 (29 / 34) | ≈ 0,28 |

La « dernière correction » (guillemets ouvrants exclus de la règle `citation`) a été faite **au vu du jeu de validation**, après une régression introduite pendant la mise au point : la colonne du milieu est donc optimiste. Le rappel est estimé en repondérant les deux strates par leur taille dans l'entrepôt ; il repose sur quelques cas manqués seulement (4 sur 41) et reste très incertain. L'ordre de grandeur est sûr : **les règles ne trouvent qu'une minorité des apparitions**. Un test dbt (`assert_invites_precision_validation`) échoue si la précision sur le jeu de validation passe sous 0,8.

Un premier tirage de validation a été annoté sur un affichage qui ne correspondait pas au fichier enregistré (le tirage aléatoire de DuckDB n'est pas reproductible d'une exécution à l'autre). Ces annotations ont été jetées et le fichier réel a été annoté de nouveau.

## 6. Limites et biais connus

- **La détection dépend de la chaîne.** Les chaînes qui nomment leurs invités dans le titre ou au début de la description (Ligne Droite : « … - Nom » ; Thinkerview : « Nom : député… » ; matinales de Frontières : « nous recevons Nom ») sont bien couvertes ; les autres presque pas. Les nombres d'apparitions ne sont **pas comparables d'une chaîne à l'autre**, et l'absence d'une chaîne de la figure ne dit rien de ses invités.
- Hypothèse de lecture des parts : à l'intérieur d'une chaîne, la probabilité de détection ne dépend pas de la famille de l'invité. Elle est plausible (les conventions de titre sont celles de la chaîne) mais non vérifiée.
- **« Parole donnée ou relayée »** : les extraits (discours, passages sur d'autres médias) comptent avec les invitations. Sur une chaîne qui commente beaucoup l'exécutif, une forte part « Renaissance » peut refléter des citations de ministres, pas des invitations.
- Seules les personnes de la liste suivie comptent. Les journalistes, essayistes et militants invités, souvent majoritaires, sont invisibles.
- Les membres du gouvernement sans groupe ni parti dans AMO (Bayrou, Lecornu, Dati…) sont « non classés ». À corriger par l'appartenance partisane de Wikidata (P102).
- Homonymes : « Laurent Alexandre » (essayiste et député), « Sarkozy » (Louis Sarkozy), « Le Pen » (Jean-Marie Le Pen) peuvent être pris pour une personne de la liste. C'est une limite de la détection des mentions, rare dans l'échantillon (3 cas sur 200).
- Sont prises en compte toutes les vidéos depuis juin 2024 : une chaîne qui a changé de ligne est lue sur l'ensemble de la période.

## 7. Lecture recommandée

Résultats au 2026-12-03, pour les 4 chaînes qui ont au moins 20 apparitions détectées :

- Ligne Droite (174 apparitions, 13 familles) : RN 40 %, UDR 21 %, Les Patriotes 7 %, puis UPR, LR, Debout la France autour de 5 %.
- Frontières (98, 10 familles) : RN 45 %, Reconquête 15 %, UDR 13 %, Les Patriotes 8 %.
- Omerta (40, 6 familles) : UPR 33 %, Les Patriotes 28 %, Debout la France 18 %.
- Thinkerview (23, 13 familles) : aucune famille au-dessus de 17 % (LFI), puis Debout la France, Renaissance, UPR, UDR, Reconquête, LIOT autour de 9 %.

Formuler : « parmi les intervenants politiques repérés sur la chaîne X, la famille Y revient dans N % des cas (sur M apparitions détectées) ». Ne pas écrire « la chaîne X invite surtout Y » sans la réserve de détection, ni comparer le volume d'invités de deux chaînes.

## 8. Effets de publication et rétroaction

- Risque de lecture en **classement du pluralisme** entre chaînes : la figure ne le permet pas (détection inégale). Ne pas publier de score unique de diversité par chaîne.
- Risque d'**étiquetage** d'une chaîne par la famille dominante de ses invités. La mesure décrit des intervenants, pas une ligne éditoriale.
- Les chaînes pourraient changer leurs titres (rendre leurs invités plus ou moins visibles) : surveiller l'évolution de la part de vidéos détectées par chaîne.

## 9. Historique

| Version | Date | Changement |
|---|---|---|
| 0.1 | 2026-12-03 | Première version : 5 règles, familles par groupe parlementaire, jeux de mise au point (120) et de validation (80). |
