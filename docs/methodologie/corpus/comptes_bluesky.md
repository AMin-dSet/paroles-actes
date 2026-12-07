# Description de corpus : comptes Bluesky (pilote)

| Champ | Valeur |
|---|---|
| Question visée | Que disent les responsables politiques, dans leurs propres mots et à date précise, hors de l'hémicycle et des communiqués ? Sert les thèmes par période et l'évolution des positions. |
| Sources | AppView publique de Bluesky, voir [docs/sources.md](../../sources.md#réseaux-sociaux--bluesky-pilote) |
| Période | de la création de chaque compte (2023) à la date de collecte ; quelques archives importées remontent à 2012 |
| Date de collecte | 2026-12-07 (instantané complet, 120 comptes, aucune erreur) |
| Version des données | `data/raw/reseaux/bluesky/` : un instantané par compte, réécrit à chaque collecte |
| Volume | 120 comptes ; 63 386 posts, dont 20 673 réponses et 4 189 probablement importés |

## Composition (2026-12-07)

| Type (`type_acteur`) | Comptes | Posts | Remarques |
|---|---|---|---|
| `personnalite` | 104 | 53 736 | Mandats d'après Wikidata : 68 à l'Assemblée seulement, 21 au Parlement européen, 8 au Sénat, 7 cumulant deux de ces mandats |
| `parti` | 16 | 9 650 | LFI, Les Écologistes, PS, PCF, Place publique, L'Après, GRS, MoDem, Radicaux de gauche, Parti animaliste, Parti pirate, REV, Volt, Équinoxe, Solution démocratique, Unser Land |

**Orientation des comptes de personnalités** (groupe à l'Assemblée au jour du dernier post, sinon parti de la fiche) :

| Groupe | Comptes |
|---|---|
| Écologistes (ECOS) | 24 |
| LFI | 24 |
| PS (SOC) | 12 |
| Renaissance (EPR) | 4 |
| LR et Droite républicaine | 2 |
| PCF (GDR) | 2 |
| MoDem | 1 |
| Place publique | 1 |
| Non-inscrit | 1 |
| Sans fiche dans `int_personnes` (surtout des eurodéputés et des sénateurs) | 33 |

**Aucun compte RN** : le compte du parti et celui de Jordan Bardella, renseignés dans Wikidata, sont introuvables. **Le corpus est très majoritairement de gauche et écologiste.** C'est un fait de la plateforme : après la fin 2024, ce sont surtout la gauche, les écologistes et une partie des journalistes qui ont rejoint Bluesky. Ce n'est pas un choix de la sélection, mais toute comparaison doit le rappeler. Bluesky ne dit rien de la droite et de l'extrême droite.

**Activité très inégale** : la médiane est de 342 posts par compte, et le maximum de 4 433. Depuis 2025, Clémentine Autain, Bastien Lachaud, Sandrine Rousseau et Thomas Pellerin-Carlin ont chacun publié plus de 1 700 posts. 13 comptes ont plus de 10 000 abonnés ; 31 en ont moins de 1 000.

## Critères d'inclusion

1. **Personnalités** : parlementaires vivants (Assemblée, Sénat, Parlement européen pour les Français) dont l'identifiant Bluesky est renseigné dans Wikidata (P12361), dont le compte existe et a au moins un post. Rattachées à `int_personnes` par l'identifiant de l'Assemblée, sinon par le nom (82 sur 104).
2. **Partis** : partis français dont l'identifiant Bluesky est dans Wikidata, avec un compte existant.
3. **Recherche** : `make comptes-bluesky`, au 2026-12-05. On a trouvé 138 comptes, dont 122 existants ; 2 sans post ont été écartés.

## Contrôle de l'identité des comptes

Un compte peut usurper l'identité d'une personnalité, et Wikidata est modifiable par tous. La colonne `verification` du seed indique le degré de confiance :
- `valide` : vérifié par Bluesky (63 comptes) ;
- `domaine` : pseudo sur un nom de domaine (2 comptes) ;
- `aucune` : pseudo en `bsky.social` sans vérification (55 comptes), **à contrôler à la main** avant toute citation (site officiel, renvoi depuis un autre compte officiel).

Un compte mal identifié passe à `statut_collecte = retire` : ses posts sont alors effacés de nos fichiers à la collecte suivante.

## Lacunes connues

- **16 identifiants Wikidata sont introuvables** : pseudo changé, compte supprimé ou erreur de Wikidata. Parmi eux : Jean-Luc Mélenchon, Jordan Bardella, François Bayrou, Éva Sas, Cyrielle Chatelain, Danielle Simonnet, Éric Bothorel, Pouria Amirshahi, le RN, le NPA, Génération·s. À rechercher par nom, avec contrôle d'identité.
- Les ministres, et les personnalités sans mandat parlementaire, ne sont pas cherchés.
- **Les dates peuvent être antidatées** : une archive importée de X garde ses dates d'origine (le plus ancien post est de 2012). `importe_probable` signale les 4 189 posts indexés plus de 7 jours après leur date. Pour mesurer l'activité *sur Bluesky*, on les exclut ; pour dater un énoncé, on peut les garder.

## Validation (pilote)

- **Collecte** : 120 comptes sur 120, aucune erreur. Le nombre de posts collectés est proche du compteur du profil, l'écart venant des republications, que l'on exclut.
- **Thèmes** : les pics des posts Bluesky tombent sur les événements de la chronologie et sur ceux de l'exécutif :
  - retraites en octobre 2025 (suspension de la réforme) ;
  - éducation en octobre 2026 (mobilisation lycéenne) ;
  - sécurité en novembre 2025.
  Le Proche-Orient atteint 14 % des posts d'un mois (septembre 2025), contre 3 % en séance : c'est l'effet de la composition du corpus.
- **Positions** (pilote reconnaissance faciale) : 10 posts parlent de reconnaissance faciale ou de vidéosurveillance algorithmique, tous de comptes de gauche. Le 6 mai 2025, Sandra Regol écrit : « Dans une interview, Gérald Darmanin a vanté les mérites de la reconnaissance faciale ». Ce post date la déclaration de Darmanin évoquée dans le module positions. L'entretien d'origine reste à retrouver : celui de France Inter du 30 avril 2025 est un candidat (vie-publique.fr, métadonnées seulement).

## Lecture recommandée

- Toujours dire « sur les comptes Bluesky suivis », et rappeler que ce corpus est de gauche à une écrasante majorité.
- Comparer des parts ou des moyennes par compte, jamais des totaux par camp.
- Ne pas lire une absence de Bluesky comme un silence de la personne.
