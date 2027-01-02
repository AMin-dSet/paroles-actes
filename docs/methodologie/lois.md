# Fiche : les lois et leurs votes

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.2 |
| Modèles dbt | `mart_lois`, `mart_lois_scrutins`, `mart_lois_votes_groupes` (avec `int_lois`, `int_lois__etapes`, `int_lois__scrutins`, `int_lois__resumes`) |
| Page | onglet « Lois » du site (`site/lois.html`, données : `analysis/construire_lois.py`) |
| Dernière mise à jour | 2026-12-27 |

## 1. Question

Pour chaque loi promulguée depuis juillet 2022 : d'où vient-elle, par quelles étapes est-elle passée, et qui l'a votée à l'Assemblée ?

## 2. Quelles lois

Toutes les lois promulguées depuis le 1er juillet 2022 (début de la 16e législature à peu près, comme le reste du site) : 312 au 24 décembre 2026, dont 83 qui approuvent un accord international. Trois sources officielles se complètent :

| Source | Apport | Limite |
|---|---|---|
| Dossiers législatifs de l'Assemblée | étapes datées, scrutins, auteurs, numéro de la loi | fichier régénéré irrégulièrement (11 jours de retard au 24 décembre 2026) |
| Dossiers de Légifrance (DOLE, DILA) | exposé des motifs, liens | sans la plupart des accords internationaux ; un jour ou plus de retard |
| Journal officiel (JORF, DILA) | lois publiées le jour même, travaux préparatoires | lu sur les 10 derniers jours seulement |

**Dossier de la loi.** Il est trouvé par la première règle qui s'applique : le dossier cite la loi (297 lois) ; Légifrance renvoie au dossier (3) ; les travaux préparatoires imprimés au Journal officiel donnent les numéros des textes de l'Assemblée (12). Les 312 lois ont un dossier, un seul chacune. Contrôle : pour les 43 lois lues au Journal officiel, la troisième règle donne toujours le même dossier que les autres.

**Titre affiché.** Titre officiel sans « visant à » ; ce n'est pas un nom d'usage. Les noms d'usage de la chronologie du site (« Loi Duplomb ») servent à la recherche.

**Résumé.** Deux ou trois phrases écrites par vie-publique.fr (DILA), reprises mot pour mot, avec leur date et le lien vers l'explication complète. 217 lois en ont un, dont 206 des 229 hors accords internationaux (90 %) ; vie-publique.fr laisse de côté des textes surtout techniques (ratifications d'ordonnances, prorogations). Le résumé est trouvé par la première règle qui s'applique (`int_lois__resumes`) :

| Règle | Lois | Contrôle |
|---|---|---|
| Légifrance renvoie à la page du résumé | 147 | la date écrite dans le titre du résumé est celle de la loi (test `assert_lois_resumes_de_la_bonne_loi`) |
| même date, et au moins 70 % des mots du titre officiel | 70 | les 70 paires de titres relues le 2026-12-24 : aucune erreur |

Un projet garde son numéro sur vie-publique.fr quand il devient une loi, et son résumé est alors réécrit. Si le site ne connaît encore que l'ancien, la page l'indique (« écrit avant la promulgation »). Au 24 décembre 2026, aucun n'est dans ce cas.

## 3. Comment l'Assemblée a adopté la loi

Dernière décision de l'Assemblée (ou du Congrès, pour une révision de la Constitution) :

| Mode | Lois | Sens |
|---|---|---|
| Scrutin public | 222 | vote de chaque député enregistré |
| Main levée | 81, dont 61 accords internationaux | résultat seul : aucun décompte n'existe |
| Article 49, alinéa 3 | 9 | adoptée sans vote |

Une adoption à main levée ne dit rien de l'ampleur du soutien : ne pas la lire comme une unanimité.

**Correction de la source.** L'Assemblée note souvent « modifié » quand le Sénat adopte un texte sans y toucher. Les deux chambres devant adopter le même texte, le dernier vote avant la promulgation ne peut pas l'avoir modifié : il est affiché « adopté sans modification » (76 lois, `resultat_corrige`). Vérifié au Journal officiel sur la loi n° 2026-1237.

## 4. Quels scrutins portent sur quelle loi

L'Assemblée n'indique le dossier d'un scrutin que depuis 2025. Un scrutin est rattaché par la première règle qui s'applique : le dossier de la loi cite le vote sur l'ensemble ou la motion de censure ; le scrutin cite le dossier ; son intitulé nomme un texte que les deux premières règles relient à un seul dossier de la législature ; ce texte a le titre de la loi ; la motion de censure a été votée le jour où la loi a été considérée comme adoptée par l'article 49, alinéa 3. Un scrutin est rattaché à une loi au plus, jamais après sa promulgation. Quand seul le titre sert de lien, le texte doit aussi avoir été déposé avant le scrutin : deux budgets d'une même année portent le même titre (août et décembre 2022).

## 5. Votes des groupes

- **Votants** : pour, contre et abstentions, rapportés à l'effectif du groupe ce jour-là (donnée de la source). Un député absent n'a pas pris position ; les raisons d'une absence ne sont pas dans les données.
- **Position** : celle qui réunit le plus de voix parmi les votants ; « partagé » en cas d'égalité. Pas de position pour les non-inscrits, qui ne forment pas un groupe.
- **Cohésion** : part alignée, c'est-à-dire part des votants qui ont pris la position majoritaire, abstentions comprises (voir [cohesion_accord_groupes.md](cohesion_accord_groupes.md)). Non calculée sous 3 votants. L'indice de Rice n'est pas utilisé ici : il ignore les abstentions, et un groupe partagé entre pour et abstention y paraîtrait unanime.
- **« Autre que la majorité de son groupe »** : constat sur un vote, sans jugement ni déduction sur une « loyauté ».
- **Ordre des groupes** : places dans l'hémicycle (seed `familles_politiques`).
- **Motions de censure** : seuls les votes pour sont enregistrés.

Contrôle : la somme des groupes égale le total officiel, à 2 voix près, pour tous les votes finaux (test `assert_lois_votes_groupes_somment`). Le vote du Congrès du 4 mars 2024 n'a pas de détail par groupe dans la source.

## 6. Limites

- **Sénat** : étapes et résultats seulement, pas les votes des sénateurs.
- **Lois promulguées seulement** : un texte rejeté ou en cours d'examen n'apparaît pas. La page ne dit donc rien des propositions qui échouent.
- **Un vote sur l'ensemble** ne dit pas ce qu'un groupe pense de chaque mesure ; les scrutins sur les amendements, listés en dessous, sont un complément partiel, car la plupart des amendements sont votés à main levée.
- **Exposé des motifs** : écrit par les auteurs pour défendre leur texte, avant toute modification. Il est cité tel quel, replié sous une ligne quand la loi a un résumé, et manque pour 97 lois hors accords internationaux. 12 lois n'ont ni l'un ni l'autre.
- **Résumés** : le choix des mots et des mesures citées est celui de vie-publique.fr, site d'information de l'État. Aucune analyse du contenu des lois n'est faite ici, sauf dans la section « Sur le même sujet », rédigée par une IA et signalée comme telle ([fils.md](fils.md)).

## 7. Historique

| Version | Date | Changement |
|---|---|---|
| 0.2 | 2026-12-24 | Résumés de vie-publique.fr. Une loi de 2024 au titre mal lu est reconnue comme accord international (82 → 83). |
| 0.1 | 2026-12-24 | Première version : 312 lois, parcours, votes des groupes et des députés. |
