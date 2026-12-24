# Fiche indicateur : comparer les acteurs sur un même thème

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.1 |
| Modèles dbt | `int_presse__articles_themes`, `int_presse__citations_themes`, `int_personnes__familles`, `int_acteurs__documents`, `int_acteurs__documents_themes`, `int_documents_termes`, `mart_themes_acteurs`, `mart_themes_acteurs_temps`, `mart_themes_vocabulaire` ; seeds `mots_vides`, `familles_autodesignation` |
| Page | `site/` et `analysis/construire_site.py` → `data/out/site/index.html` (`make site`) |
| Dernière mise à jour | 2026-12-20 |

## 1. Question

Sur un thème donné, quelle place lui donne chaque média, chaque groupe de l'Assemblée et chaque personnalité, à quel moment, et avec quels mots ?

## 2. Définition

- **Place du thème** (`mart_themes_acteurs`) : documents de l'acteur qui mentionnent le thème / documents de l'acteur sur la période, avec intervalle de Wilson à 95 %. Les thèmes sont repérés par les motifs du seed `themes` ([themes_periodes.md](themes_periodes.md)).
- **Dans le temps** (`mart_themes_acteurs_temps`) : la même mesure par jour (médias), par mois (groupes), par trimestre (personnes). Un pas absent est une absence de données, jamais un zéro.
- **Mots distinctifs** (`mart_themes_vocabulaire`) : mots et expressions employés plus souvent par un acteur que par les autres acteurs du même type **quand ils parlent du même thème**. Score : rapport de cotes logarithmique avec a priori centré sur la fréquence générale du terme, divisé par son erreur type (Monroe, Colaresi et Quinn, « Fightin' Words », *Political Analysis*, 2008).
- **Personnalités nommées** (`int_presse__citations_themes`) : personnes dont le nom apparaît dans les articles du thème.

On ne compare que des acteurs du même type : un article et un paragraphe de séance ne sont pas la même unité.

## 3. Corpus

| Acteur | Document | Période |
|---|---|---|
| Média (33) | article des flux RSS | depuis le 1er décembre 2026 |
| Groupe de l'Assemblée (11) et Gouvernement | paragraphe d'intervention en séance, « passage » sur la page | 16e ou 17e législature |
| Personne | ses propres paragraphes, quelle que soit sa fonction | 16e ou 17e législature |

- **Groupes** : appartenance à la date de la séance ; les groupes de la 16e législature rejoignent la famille de leur successeur (RE et EPR, LR et DR…). Les non-inscrits ne forment pas un groupe et sont écartés. Les ministres forment l'acteur « Gouvernement ».
- **Exclus** : présidence de séance, interruptions, et 48 paragraphes de séances du 3 décembre 2026 dont le numéro est réutilisé par la source pour plusieurs orateurs (attribution incertaine).
- **Bluesky n'est pas utilisé** : aucun compte RN parmi les comptes suivis, la comparaison entre groupes serait faussée.

## 4. Paramètres

Mêmes valeurs pour tous les acteurs d'un même type (`vars` de `dbt/dbt_project.yml`).

| Paramètre | Valeur | Raison |
|---|---|---|
| `longueur_resume_comparable` | 200 caractères | les résumés RSS vont de 0 à 6 500 caractères : sans coupe, LCP (article entier) mentionnerait 7 fois l'immigration au lieu d'une |
| `min_documents_acteur` | 100 | en dessous, la part est affichée comme fragile (rond vide) |
| `min_articles_vocabulaire` / `min_passages_vocabulaire` | 10 / 30 | un article pèse plus qu'un paragraphe |
| `min_documents_terme` | 3 documents, sur 2 jours différents | écarte les mots d'un seul discours ou d'une seule dépêche ; pour un groupe, au moins 2 membres |
| `min_score_vocabulaire` | 2,58 | seuil à 99 % d'une comparaison isolée |

Deux corrections propres à la presse et aux groupes :

- **Signatures d'antenne** : « a déclaré X, ce lundi sur CNews » ne compte pas comme une mention du thème « Médias ». Sans cela, 131 des 133 articles de CNews et les 25 d'Europe 1 y entraient à tort.
- **Nom du groupe** : « au nom du groupe Horizons… » ne fait pas de « horizons » un mot distinctif d'Horizons. Le même mot employé par un autre groupe est gardé.

## 5. Validation (version 0.1)

- **Thèmes dans la presse** : relecture de 69 articles tirés au hasard (3 par thème). Environ 8 sont hors sujet : « climat de peur », « fin de vie » de serveurs informatiques, « destitution » du président du Paraguay, deux « retraités » victimes d'un meurtre… Relecture par Claude, à refaire par une personne sur un échantillon plus grand.
- **Mots distinctifs** : lecture des listes sur quatre thèmes. Les termes attendus ressortent des deux côtés (immigration, 17e législature : « immigration massive » au RN, « submersion migratoire » à l'UDR, « xénophobes » et « déclaration des droits » à LFI, « enfermement » au GDR). Pas de jeu de référence : c'est un outil de **découverte**, pas une mesure validée.
- **Cohérence** : les sommes par jour, mois ou trimestre redonnent les totaux de la période (test `assert_themes_acteurs_bornes`) ; chaque groupe a une famille (`assert_groupes_an_ont_une_famille`).

## 6. Limites et biais connus

- **Presse récente** : collecte depuis le 1er décembre 2026, incomplète du 10 au 15 décembre (aucune collecte lancée entre le 9 et le 17, et les flux ne gardent que leurs derniers articles). Les écarts entre médias sont fragiles ; la page signale les jours concernés.
- **Médias absents** : ceux qui s'opposent à la fouille de textes ou bloquent la collecte (Le Figaro, Le Parisien, franceinfo, Les Échos…). Voir [sources.md](../sources.md).
- **Le flux n'est pas le journal** : chaque média choisit ce qu'il y met, et le total mélange politique, sport et faits divers. Une part faible peut venir d'un flux plus généraliste.
- **Mentionner n'est pas traiter**, et un mot distinctif peut venir d'une citation de l'adversaire (« rassemblement national » chez LFI).
- **Ni ton, ni sens** : rien ici ne dit si un acteur est pour ou contre.
- **Beaucoup de comparaisons** : avec des milliers de termes testés, quelques mots passent le seuil par hasard, surtout chez les personnes qui ont peu de passages.
- **Personnalités hors Assemblée** : pas de passages en séance, seulement leur nom dans la presse. La famille d'une personne est celle de son dernier groupe ou parti connu ; certains ministres n'en ont pas dans nos sources (« étiquette inconnue »).

## 7. Lecture recommandée

« Du 1er au 20 décembre 2026, N % des articles collectés de ce média mentionnent le thème, contre P % pour l'ensemble des médias suivis », avec l'intervalle. Deux intervalles qui se recouvrent largement ne permettent pas de conclure. Les médias sont rangés par type puis par ordre alphabétique et les groupes selon l'hémicycle : aucune liste n'est un classement.

## 8. Effets de publication et rétroaction

- Risque de reprise en palmarès (« le média qui parle le plus de… ») : pas de tri par valeur sur la page, marge d'erreur toujours visible.
- Risque de lire les mots distinctifs comme un portrait : ils décrivent un écart de fréquence sur un thème et une période.
- **Avant toute mise en ligne** : réexaminer L'Humanité et La Croix, collectées par dérogation pour un usage local, l'affichage des titres de presse, et les conditions de l'API YouTube pour la courbe correspondante (voir [sources.md](../sources.md)).

## 9. Historique

| Version | Date | Changement |
|---|---|---|
| 0.1 | 2026-12-20 | Première version : médias, groupes et personnes sur 23 thèmes, page locale. |
