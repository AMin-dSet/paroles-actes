# Fiche indicateur : l'attention aux grands thèmes dans le temps

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.5 |
| Modèles dbt | `int_corpus_documents` (avec `int_dila__doublons_seance`), `int_documents_themes`, `mart_themes_mois`, `mart_themes_an_groupes_trimestre`, `mart_themes_executif_mois` (avec `int_executif__membres`, `int_executif__documents`) ; seeds `themes`, `evenements` |
| Figure | `analysis/graph_chronologie.py` → `data/out/chronologie_themes.html` |
| Dernière mise à jour | 2026-12-24 |

## 1. Question

Quand un sujet monte-t-il dans l'espace public, qui en parle (Assemblée, exécutif, chaînes YouTube), et le Parlement s'en saisit-il (débats, textes, votes) ? C'est le socle de la **lecture par période** que suivent toutes les analyses du projet : évolution du climat général, déplacement de la fenêtre d'Overton, éléments de langage.

## 2. Définition

- **Document** : une unité datée d'une source (`int_corpus_documents`) : un paragraphe d'intervention en séance (présidence et interruptions exclues), un texte inscrit à l'ordre du jour, un scrutin (titre et dossier), un document de l'exécutif (titre sans la fonction de ses intervenants, thématiques et descripteurs de vie-publique.fr ; sans ses prises de parole en séance de l'Assemblée, déjà comptées dans la séance), un titre de vidéo YouTube, un article de presse (titre et résumé).
- **Thème** : liste de motifs sur le texte normalisé (minuscules, sans accents), avec motif d'exclusion facultatif (`dbt/seeds/themes.csv`, 23 thèmes). Mêmes règles pour toutes les sources et tous les acteurs.
- **Part mensuelle** (`mart_themes_mois`) : documents du mois qui mentionnent le thème / documents du mois, par source. Un mois compte si la source y a au moins 30 documents (`min_documents_mois`).
- **Membres de l'exécutif qui en parlent** (`mart_themes_executif_mois`) : membres de l'exécutif ayant au moins un document du mois qui cite le thème, rapportés à l'effectif moyen en fonction ce mois-là. Chacun compte une fois, quel que soit son nombre de documents : la mesure dit l'étendue (combien de membres s'emparent du sujet), la part des documents dit le volume. Affichée dans l'infobulle du panneau « Exécutif » du site.
  - *Membres* (`int_executif__membres`) : mandats « Gouvernement » de l'Assemblée (AMO20) ; à la fin d'un gouvernement (au moins dix mandats clos le même jour), prolongés jusqu'à l'entrée du suivant (au moins dix mandats ouverts le même jour), 35 jours au plus, car les ministres démissionnaires continuent de parler (170 mandats prolongés) ; ministres de vie-publique.fr qu'aucun mandat ne couvre, de leur première à leur dernière prise de parole comme ministre (10 personnes, dont Sabrina Agresti-Roubache de juillet 2023 à août 2024) ; le Président de la République. Anciens ministres et responsables étrangers (qualité nommant un pays) exclus.
  - *Effectif moyen* : jours en fonction des membres / jours du mois, pour ne pas compter deux gouvernements le mois d'un remaniement. De 25 (janvier 2024 : premier gouvernement Attal, 14 ministres jusqu'au 8 février) à 43 ; médiane 42.
  - *Documents d'un membre* (`int_executif__documents`) : ceux où il est orateur (7 381 documents), et les communiqués sans orateur de l'institution qu'il dirige ce jour-là (1 243) : Présidence → le Président ; Premier ministre et ses services → le Premier ministre (mandats de l'Assemblée) ; ministère des Affaires étrangères → le dernier orateur avant ce jour ayant la qualité « Ministre de l'Europe et des affaires étrangères ». Les comptes rendus du Conseil des ministres (rédigés par le Secrétariat général du Gouvernement) ne sont attribués à personne ; seuls les ministres qu'ils nomment comptent. 183 documents restent sans membre (174 du Conseil des ministres).
- **Part par groupe** (`mart_themes_an_groupes_trimestre`) : paragraphes d'un groupe (à la date de la séance) qui mentionnent le thème / paragraphes du groupe, par trimestre ; les ministres forment une ligne « Gouvernement ».

Lecture : les sources n'ont ni la même nature ni la même taille (un paragraphe, un titre de vidéo, un scrutin). On compare **la forme et le calendrier** des courbes d'une source à l'autre, pas leurs niveaux. La figure rapporte chaque courbe à son propre maximum.

## 3. Corpus et fenêtres

| Source | Période couverte | Volume |
|---|---|---|
| Séance de l'Assemblée (16e et 17e législatures) | juin 2022 → décembre 2026 | 275 608 paragraphes |
| Textes à l'ordre du jour | juin 2022 → décembre 2026 | 3 698 |
| Scrutins publics | juillet 2022 → décembre 2026 | 14 468 |
| Exécutif (DILA, depuis juin 2022, hors séance de l'Assemblée) | juin 2022 → décembre 2026 | 8 807 (9 393 moins 586 prises de parole en séance) |
| YouTube (chaînes suivies) | juin 2024 → décembre 2026 | 102 880 |
| Presse RSS | depuis le 1er décembre 2026 | 3 760 |
| Bluesky (120 comptes de parlementaires et de partis, pilote) | surtout 2025 → décembre 2026 | 63 386 posts |

Les mouvements antérieurs à 2024 ne sont visibles que dans la séance et l'exécutif ; la presse sur la durée passera par les comptages Media Cloud. L'archive de la 16e législature contient une séance datée de février 2021 (anomalie de la source), sans effet sur les mois couverts.

## 4. Chronologie des événements

`dbt/seeds/evenements.csv` : 67 événements de février 2022 à novembre 2026 (élections et nominations à Matignon, invasion de l'Ukraine, 7 octobre, émeutes de 2023, loi immigration, Nouvelle-Calédonie, condamnations de Marine Le Pen et de Nicolas Sarkozy, taxe Zucman, budgets par 49.3, dissolution, réforme des retraites de 2023, censure du gouvernement Barnier, chute du gouvernement Bayrou, « Bloquons tout », notations Fitch et S&P, guerres impliquant l'Iran, crise de l'énergie, mobilisation lycéenne et manifestation du 17 octobre 2026, mégabassines, centres de données, pétition contre CNews…).

Règle : **chaque date vient d'un document de nos sources**, jamais de mémoire : scrutin (date du vote), texte débattu (date de séance), discours de l'exécutif (date de prononciation), à défaut titre de vidéo d'information daté ; la colonne `datation` dit lequel, et quand la date est celle de la première trace et non de l'annonce (notations). Deux tests vérifient que chaque thème cité existe et que chaque référence pointe vers un document présent (un texte : inscrit à l'ordre du jour d'une séance ce jour-là ; le lien « source » renvoie au compte rendu de cette séance, `int_evenements`). Toutes les lignes sont « à valider » par une personne.

Sous certains événements, « Et ensuite ? » et « Et avant ? » donnent la suite et les antécédents ([fils.md](fils.md)).

Exemple de correction apportée par les données : Fitch a abaissé la note de la France à **A+** (et non AA+) mi-septembre 2025 ; S&P a fait de même le 17 octobre 2025.

## 5. Validation (version 0.1)

- **Précision des motifs** : relecture de 92 extraits tirés au hasard (4 par thème, séance, scrutins, exécutif, YouTube). Faux positifs repérés et corrigés en version 0.1 : « électricité » et « carburant » seuls (métaphores, Gaza), « insécurité alimentaire », « mesure de justice » au sens d'équité, médias de diffusion cités dans les titres de l'exécutif (« interview à CNews »). Relecture par Claude, à refaire par une personne sur un nouvel échantillon.
- **Motif éducation (version 0.4)** : le motif ne reconnaissait ni « éducation prioritaire » ni « enseignement » (exemple : conférence de presse de Gabriel Attal du 20 janvier 2024, titre « …l'éducation prioritaire (REP et REP+)… », descripteurs « Politique de l'enseignement », « Éducation prioritaire », non comptée). Dix termes candidats testés sur tout le corpus, 8 extraits relus par terme. Retenus : « éducation prioritaire » (8/8), « enseignement » suivi d'un qualificatif (scolaire, primaire, secondaire, supérieur, professionnel, agricole, privé, public…), « l'enseignement », « établissement(s) d'enseignement », « scolaire(s) » (harcèlement, inclusion, carte, restauration scolaires), « scolarisation », « scolarité ». Écartés : « éducation » seul (éducation routière, éducation des enfants au sens parental, listes de services publics), « enseignements » au pluriel (« tirer les enseignements de… »), « université(s) » (4/8 : diplôme d'université de gériatrie, université des métiers du nucléaire), « baccalauréat » (4/8 : niveaux de diplôme dans des statistiques), « élève(s) » (sans accents, se confond avec « élevé »). Échantillon final de 26 documents nouvellement comptés : 23 pertinents ; les 3 erreurs viennent de l'exécutif, où le titre du ministre de l'Enseignement supérieur classe en éducation des discours sur la recherche (voir limites). Documents comptés, avant → après : séance 11 186 → 13 321 (+19 %), exécutif 415 → 601 (+45 %), YouTube 1 837 → 2 011 (+9 %), presse 721 → 779, Bluesky 2 169 → 2 475, scrutins 35 → 158. Relecture par Claude, à refaire par une personne.
- **Motifs agriculture et climat (version 0.5)** : élargis quand le retrait des fonctions ministérielles a montré des documents pertinents qui n'étaient comptés que par le titre de leur auteur (agriculture : 5 à 6 sur 8 ; climat : 4 sur 8). Termes testés sur tout le corpus, 8 extraits relus par terme. Agriculture, retenus : « agricole(s) » (8/8, récupère 40 des 51 documents perdus), « élevage(s) » (8/8), « agroalimentaire » (6/8). Climat, retenus : « protection, politique, droit ou code de l'environnement » (8/8, récupère 40 des 73), « décarbonation » (8/8) ; non retenus : « environnemental », « pollution », « déchets » (précis, mais ils élargissent le thème sans récupérer de documents perdus), « écologique » (nom de la NUPES, « union populaire, écologique et sociale »). Justice, non retenus : « tribunal », « juridiction », « greffier » (récupèrent 0 à 1 document), « judiciaire » (« redressement judiciaire »), « juges » (« jugés »). Documents comptés, avant → après : agriculture séance 10 718 → 14 530 (+36 %), YouTube 1 044 → 1 208, presse 122 → 172 ; climat séance 11 103 → 12 896 (+16 %), YouTube 528 → 541. Relecture par Claude, à refaire par une personne.
- **Rappel** : non mesuré. Un document qui traite d'un thème sans en employer les mots n'est pas compté.
- **Cohérence avec la chronologie** : les pics tombent sur les événements datés indépendamment (retraites début 2023 en séance et dans l'exécutif ; dette à l'automne 2025 ; Iran en juin 2025 et mars 2026 ; énergie à l'hiver 2022-2023 et en mars 2026 ; éducation en octobre 2026).

## 6. Limites et biais connus

- Un thème cité n'est pas un thème traité : les interviews de l'exécutif balayent souvent plusieurs sujets, et un paragraphe peut évoquer un sujet en passant.
- Les listes de mots sont des choix : elles portent le vocabulaire de certains camps plus que d'autres (« submersion migratoire » contre « exilés », par exemple). Le suivi des expressions propres à chaque groupe (fenêtre d'Overton) est l'étape suivante.
- La taille des sources varie dans le temps (sessions parlementaires, rythme de publication des chaînes) : la part corrige le volume, pas la composition. Pour l'exécutif, la part des Affaires étrangères va de 6 % à 39 % des documents selon le mois ; recalculée à poids fixes par émetteur (Élysée, Conseil des ministres, Affaires étrangères, reste du gouvernement), la courbe reste corrélée à 0,94 au moins avec la courbe publiée pour chacun des 23 thèmes (exploration du 2026-12-24) : l'effet existe mais reste petit devant les variations des thèmes, sauf exception (Iran, mars 2026 : 23,6 % publié, 19,2 % à poids fixes).
- Titres ministériels dans l'exécutif (corrigé en version 0.5) : le titre de vie-publique.fr nomme la fonction de l'orateur (« Déclaration de Mme X, ministre de l'agriculture…, sur … »), si bien qu'un document était compté dans le thème du portefeuille de son auteur quel qu'en soit le sujet. `int_corpus_documents` retire désormais du titre la fonction de chaque intervenant (fiche de vie-publique.fr), puis toute fonction restante sous une forme plus courte (« ministre chargé des transports »), jusqu'au segment suivant ; un test vérifie qu'aucune ne reste. Effet sur les documents de l'exécutif comptés : outre-mer 432 → 349 (−19 %, surtout les documents de Gérald Darmanin, « ministre de l'intérieur et des outre-mer », sur l'immigration ou la drogue), pouvoir d'achat −15 %, justice −14 %, numérique −10 %, éducation −9 %, logement −9 % ; autres thèmes inchangés. Le retrait a montré que le titre compensait des trous de motif : l'agriculture (« politique agricole », PAC) et le climat (« politique de l'environnement ») perdaient des documents pertinents ; leurs motifs ont été élargis (§ 5) et ils passent à 453 (+11 %) et 724 (+21 %). Les documents de justice retirés sont surtout hors sujet (IVG, immigration) ; quelques-uns sur les juridictions ou les greffes sont perdus.
- Membres de l'exécutif : une seule mention dans le mois suffit (un ministre qui cite le thème une fois sur dix-huit documents compte autant que celui qui ne parle que de cela) ; un membre que vie-publique.fr n'indexe pas ce mois-là compte comme n'en ayant pas parlé. Petits nombres : un membre pèse 2 à 4 points.
- Doublons exécutif / séance : 586 documents de vie-publique.fr sont des prises de parole en séance publique de l'Assemblée (réponses aux questions au gouvernement, débats sur des textes), déjà présentes dans les comptes rendus ; ils sont retirés de l'exécutif (`int_dila__doublons_seance`) pour que les deux courbes restent indépendantes. Règle : le titre ou la circonstance nomme l'Assemblée nationale, hors auditions en commission, et l'un des intervenants parle en séance ce jour-là. Contrôle : pour 93 % des doublons qui citent un thème, tous leurs thèmes se retrouvent dans les paragraphes de séance de la même personne ce jour-là. Effet sur les courbes : 0,2 à 0,6 point en moyenne selon le thème, au plus 2,8 points (Proche-Orient, octobre 2024). Restent : discours au Sénat (non collecté), auditions, interviews. Manqués : les prises de parole de François Bayrou Premier ministre, rangées sous un identifiant négatif par l'Assemblée.
- YouTube : corpus de chaînes choisi (voir [corpus/chaines_youtube.md](corpus/chaines_youtube.md)) ; la courbe décrit ces chaînes, pas « YouTube ».
- Bluesky : comptes très majoritairement de gauche et écologistes, aucun compte RN (voir [corpus/comptes_bluesky.md](corpus/comptes_bluesky.md)) ; la courbe décrit l'agenda de ces comptes, pas celui de la classe politique. Les posts importés d'autres réseaux gardent leur date d'origine (`importe_probable`).

## 7. Lecture recommandée

« Le thème X a occupé jusqu'à N % des interventions en séance au mois M, contre P % dans les documents de l'exécutif », avec la période et la source ; ne jamais résumer une période entière par un total.

Pour comparer les acteurs entre eux sur un thème (médias, groupes, personnes), voir [comparaison_acteurs.md](comparaison_acteurs.md).

## 8. Effets de publication et rétroaction

- Risque de lire un pic comme « l'Assemblée a réagi à … » : la coïncidence n'est pas la causalité ; l'agenda parlementaire est aussi fixé par le gouvernement et les niches des groupes.
- Les listes de mots et la chronologie sont des choix publiés et révisables : toute modification est datée dans l'historique.

## 9. Historique

| Version | Date | Changement |
|---|---|---|
| 0.5 | 2026-12-24 | Exécutif : fonction des intervenants retirée du titre avant les motifs ; motifs agriculture (« agricole », « élevage », « agroalimentaire ») et climat (« décarbonation », « protection de l'environnement »…) élargis (§ 5, § 6). |
| 0.4 | 2026-12-24 | Motif éducation élargi : éducation prioritaire, enseignement (supérieur compris), scolaire, scolarisation, scolarité ; validation par échantillon (§ 5). |
| 0.3 | 2026-12-24 | Exécutif : nombre de membres qui parlent du thème, sur l'effectif moyen en fonction (`mart_themes_executif_mois`), dans l'infobulle du site. |
| 0.2 | 2026-12-24 | Exécutif : 586 prises de parole en séance de l'Assemblée retirées (doublons des comptes rendus). |
| 0.1 | 2026-12-05 | 23 thèmes, 21 événements, 16e et 17e législatures ; motifs énergie, sécurité, justice et médias resserrés après relecture. |
