# Fiche indicateur : cohésion des groupes et accord entre groupes (Assemblée nationale)

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.1 |
| Modèles dbt | `mart_vote_cohesion_groupe`, `mart_vote_accord_groupes` (à partir de `int_an__positions_groupe`) |
| Figure | `analysis/graph_accord_groupes.py` → `data/out/accord_groupes.html` |
| Corpus | [corpus/votes_an_l17.md](corpus/votes_an_l17.md) |
| Dernière mise à jour | 2026-11-30 |

## 1. Question
Quand ils votent en séance publique, les députés d'un même groupe votent-ils ensemble (cohésion) ? Et deux groupes prennent-ils la même position (accord) ? La réponse est donnée séparément selon le type de scrutin : amendement, article, ensemble d'un texte, etc.

## 2. Définitions
Pour chaque scrutin et chaque groupe, on compte les votes **pour**, **contre** et **abstention** des membres du groupe.

- **Indice de Rice** (cohésion) : |pour − contre| / (pour + contre). Il vaut 1 si le groupe vote unanimement pour ou contre, et 0 s'il se partage à parts égales. Les abstentions sont ignorées, comme dans la définition classique.
- **Part alignée** (cohésion, mesure complémentaire) : part des votes exprimés (pour, contre, abstention) égale à la position majoritaire du groupe. Elle va de 1/3 à 1 et tient compte des abstentions.
- **Part de scrutins divisés** : part des scrutins où l'indice de Rice est inférieur à 0,5, c'est-à-dire où la minorité dépasse le quart des votes pour et contre.
- **Position majoritaire** : la position (pour, contre, abstention) qui recueille le plus de votes exprimés dans le groupe. Elle n'est pas définie en cas d'égalité.
- **Taux d'accord** entre deux groupes : part des scrutins communs où leurs positions majoritaires sont identiques. Il est accompagné d'un **intervalle de confiance de Wilson à 95 %**.

Une valeur haute de cohésion indique un vote groupé. Elle ne dit rien de l'accord des députés avec la ligne du groupe : la discipline de vote, la délégation de vote et les consignes produisent aussi de la cohésion.

## 3. Corpus
Tous les scrutins publics de la 17e législature présents dans l'open data de l'Assemblée nationale (voir la description du corpus). Chaque scrutin reçoit un **type** déduit de son titre par des règles explicites (`dbt/seeds/an_regles_type_scrutin.csv`) :

| Type | Part des scrutins (au 2026-11-26) |
|---|---|
| amendement | 78,8 % |
| article | 9,3 % |
| sous_amendement | 7,8 % |
| ensemble (texte entier, y compris article unique) | 3,0 % |
| motion_procedure (rejet préalable, renvoi…) | 0,6 % |
| motion_censure | 0,2 % |
| procedure (suspension, prolongation, seconde délibération) | 0,2 % |
| partie_texte (parties des lois de finances) | 0,1 % |
| declaration (art. 50-1), confiance (art. 49-1) | < 0,1 % |

**Exclusions**
- Le code `PO0` (14 scrutins), qui n'est pas un groupe : la source ne ventile pas ces votes par groupe.
- Les **motions de censure** : seuls les votes « pour » y sont enregistrés (ne pas voter revient à s'y opposer). Cohésion et accord n'y ont pas de sens ; elles demandent un indicateur dédié (participation par groupe).
- Les couples (scrutin, groupe) avec moins de 3 votes exprimés.
- Les égalités internes, pour l'accord seulement.

## 4. Paramètres
Ils sont identiques pour tous les groupes et définis dans `dbt/dbt_project.yml` :

| Paramètre | Valeur | Justification |
|---|---|---|
| `min_votants_groupe` | 3 | En dessous, la « position du groupe » repose sur un ou deux députés présents. |
| `min_scrutins_communs` | 30 | En dessous, le taux d'accord est marqué « données insuffisantes ». L'intervalle de confiance reste publié. |

## 5. Validation
- **Ingestion** : pour chaque scrutin, la somme des votes nominatifs correspond aux totaux officiels pour et contre (test dbt `assert_group_counts_match_scrutin_totals`, 0 écart).
- **Typage des scrutins** : échantillon stratifié de 83 scrutins, jusqu'à 10 par type (`data/gold/an_types_scrutin_echantillon.csv`). 83 sur 83 sont corrects à la première relecture. **Limite** : cette relecture a été faite par l'assistant de code ; une relecture humaine indépendante reste à faire (colonne `relu_par_humain`). Un test dbt rejoue l'échantillon à chaque construction.
- **Bornes** : tests dbt sur les bornes de l'indice de Rice et de la part alignée, et sur l'intervalle de Wilson qui doit contenir le taux.
- **Validité apparente** : les groupes d'une même coalition gouvernementale ont des taux d'accord élevés (EPR–DEM : 92 %, IC 91–92 %, sur 8 788 scrutins). Ce n'est pas une validation au sens fort.
- **À faire** : comparer les résultats à une source externe qui publie des indicateurs proches (par exemple Datan ou NosDéputés), en documentant les écarts de définition.

## 6. Limites et biais connus
- **Un vote n'est pas une position.** La cohésion mesure la discipline autant que l'accord. L'accord entre groupes mesure des convergences de vote, pas une proximité idéologique.
- **Le type de scrutin change la lecture.** L'accord RN–EPR vaut 46 % sur les amendements (IC 44–47 %) mais 73 % sur les votes d'ensemble (IC 67–77 %). Les amendements, très nombreux, pèsent sur les résultats « tous types » : il ne faut jamais publier ce seul chiffre.
- **Un scrutin = un poids.** Une série de 300 amendements sur un même texte pèse 300 fois plus qu'un vote final. Pondérer par texte reste à étudier.
- **Seuls les scrutins publics sont couverts.** Les votes à main levée, de loin les plus nombreux, ne sont pas nominatifs et sont absents.
- **Présence.** Les scrutins publics se tiennent souvent devant une assemblée clairsemée. Le seuil de 3 votants est bas : sur les amendements, la « position du groupe » peut être celle de quelques députés présents.
- **Groupes successifs** : les deux UDR (2024-09 → 2025-09, puis depuis 2025-09) sont traités comme des groupes distincts. Le groupe « À Droite » (juillet à septembre 2024) n'apparaît dans aucun scrutin du corpus.
- **Égalités** : elles sont exclues de l'accord, ce qui peut favoriser les groupes de petite taille.

## 7. Lecture recommandée
- Toujours présenter les résultats **par type de scrutin**, et au moins amendements et ensemble côte à côte.
- Publier l'**intervalle de confiance** et le nombre de scrutins communs ; afficher « données insuffisantes » sous le seuil.
- **Pas de classement des groupes** (« le groupe le plus discipliné ») ni de palmarès : présenter des comparaisons et des distributions.
- Ordre d'affichage : déterminé par les données (première composante de la matrice d'accord), jamais par un axe gauche-droite choisi par nous.

## 8. Effets de publication et rétroaction
- **Reprise probable** : « le groupe X vote avec le RN dans N % des cas » ou « le groupe Y est le plus divisé ». Ces formulations transforment une mesure de convergence en verdict politique. La figure et la fiche les découragent explicitement : présentation par type, pas de classement, note de lecture.
- **Ajustement des acteurs** : un groupe peut demander des scrutins publics ou s'abstenir pour « afficher » une différence. Il faudra surveiller l'évolution du nombre de scrutins publics demandés et la part des abstentions après publication.
- **Révision** : toute modification d'un paramètre ou d'une règle de typage change la version de la fiche.

## 9. Historique
| Version | Date | Changement |
|---|---|---|
| 0.1 | 2026-11-30 | Première version : Rice, part alignée, accord avec IC de Wilson, typage des scrutins par règles. |
