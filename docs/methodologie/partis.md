# Fiche : un parti à la fois

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.1 |
| Modèles dbt | `mart_partis`, `mart_partis_groupes`, `mart_partis_rattachements`, `mart_partis_votes`, `mart_partis_propositions`, `mart_partis_orateurs_mois`, `mart_partis_prises_de_position` (avec `int_partis*` et `int_an__groupes_scrutins`) |
| Page | onglet « Partis » du site (`site/partis.html`, données : `analysis/construire_partis.py`) |
| Dernière mise à jour | 2026-12-31 |

## 1. Question

Pour un parti : qu'a dit, voté et proposé son groupe à l'Assemblée depuis juin 2022, sur quels thèmes, et quand ?

La page suit la même logique que celle d'un élu ([elus.md](elus.md)) : mêmes scrutins, mêmes textes, mêmes phrases, mêmes thèmes. Cette fiche ne décrit que ce qui change quand on passe d'une personne à un groupe.

## 2. Un parti, ici, c'est son groupe à l'Assemblée

Onze partis ont un groupe (`dbt/seeds/partis.csv`). Le groupe est suivi à travers ses noms successifs (`familles_politiques.csv`) : LR puis DR, SOC puis SOC-A puis SOC, À Droite puis UDR. Le test `assert_partis_couvrent_tous_les_groupes` signale tout nouveau groupe oublié. Les non-inscrits ne forment pas un parti.

**Un groupe n'est pas un parti.** Des députés d'autres partis ou sans parti y siègent. La page affiche donc le parti que chaque député déclare pour le financement public (`mart_partis_rattachements`) : au groupe GDR, par exemple, 10 députés sur 17 déclarent le Parti communiste. Chez Renaissance et au MoDem, presque tous déclarent la même étiquette, « Ensemble ! ».

**Un député compte dans son groupe du jour.** S'il change de groupe, ce qu'il a dit et signé avant reste à l'ancien.

**Gouvernement.** Les ministres parlent au nom du Gouvernement : leurs prises de parole ne sont comptées dans aucun parti.

## 3. Votes

Pour chaque scrutin, la position du groupe est celle qui réunit le plus de voix parmi ses votants, à partir de 3 votants (`int_an__groupes_scrutins`, commun aux pages « Élus » et « Partis »).

- **Peu de votants.** En moyenne, 37 % des membres d'un groupe prennent part à un vote. Sur 602 scrutins, les petits groupes ont souvent moins de 3 votants : la position manque pour 40 % des scrutins au groupe GDR, 37 % chez LIOT, 34 % à l'UDR (sur 335), 1 % au RN. Le nombre de votants est affiché à chaque vote.
- **Groupe partagé.** Plus d'un votant sur quatre a voté autrement que la majorité du groupe, ou égalité : 239 cas sur 5 434.
- **Voix additionnées.** Un clic sur un mois de la chronologie donne, pour chaque texte, les voix pour, contre et les abstentions des députés du groupe, puis leur somme sur tous les textes du mois, y compris ceux à moins de 3 votants. Un député y compte une fois par texte : ce sont des voix, pas des personnes. Les motions de censure sont à part.
- **Motions de censure.** Seuls les votes pour sont enregistrés. « Votée » : par plus de la moitié des membres. « Votée par une minorité » : par quelques-uns, avec leur nombre.

Le test `assert_partis_votes_somment` vérifie que les voix des groupes redonnent les votes individuels.

## 4. Propositions

Une proposition est celle d'un parti quand son premier signataire siégeait dans le groupe le jour du dépôt. Deux cas sont séparés, car ils n'engagent pas de la même façon :

| Cas | Propositions |
|---|---|
| Signées par la moitié au moins des députés du groupe | 1 822 sur 3 995 |
| Initiatives de quelques députés | 2 173 sur 3 995 |

La page montre aussi les textes d'autres groupes signés par la moitié du groupe (212). Un texte à plusieurs premiers signataires peut compter pour deux partis : il y a 3 928 textes différents.

Les groupes n'ont pas les mêmes habitudes : LFI et le RN font signer la plupart de leurs textes par la moitié du groupe au moins, LR en dépose beaucoup au nom d'un député et de quelques cosignataires. Comparer leurs nombres n'aurait pas de sens.

## 5. Prises de position

Ce sont les phrases repérées pour les élus (88 % justes sur 120 relues), sans celles des ministres et des non-inscrits : 14 845. Parmi elles, 1 125 sont dites **au nom du groupe** :

- « notre groupe », « mon groupe », « au nom du groupe » ;
- « nous voterons », « nous nous abstiendrons » ;
- le groupe nommé par un de ses membres : « le groupe Horizons votera », « le Rassemblement national s'oppose » (mots de chaque groupe : colonne `designations` de `partis.csv`).

**Précision mesurée.** 120 phrases tirées au hasard et relues le 2026-12-31 par l'assistant qui a écrit la règle, une seule fois : 117 engageaient bien le groupe (57 sur 60 pour les deux premières formules, 60 sur 60 pour la troisième). Les erreurs venaient de « les dispositions que nous voterons », où « nous » est l'Assemblée ; cette tournure a ensuite été écartée. Une relecture indépendante reste à faire.

Le résumé cite d'abord ces phrases ; à défaut, celle d'un député, toujours avec son nom. Une phrase individuelle n'engage que son auteur.

## 6. Comment ces chiffres pourraient être mal repris

- « Tel parti a voté contre » alors que 5 députés sur 47 étaient là : toujours regarder le nombre de votants.
- « 295 députés socialistes ont voté pour » : ce sont les voix de 66 députés additionnées sur les 21 textes de juin 2025.
- « Tel parti pense que… » à partir d'une phrase d'un seul de ses députés.
- « Tel parti a voté pour un texte » : un vote sur l'ensemble ne dit pas ce que le groupe pense de chaque mesure, et peut être un compromis.
- « Tel parti ne parle jamais de… » : la page compare la part du thème à celle de tous les députés, seulement en séance publique.

Il n'y a volontairement ni score, ni classement, ni distance entre partis sur cette page. L'accord entre groupes est mesuré ailleurs ([cohesion_accord_groupes.md](cohesion_accord_groupes.md)).

## 7. Limites connues

- Députés seulement : ni sénateurs, ni députés européens, ni dirigeants sans mandat, ni programme.
- Les partis sans groupe à l'Assemblée n'ont pas de page.
- Interventions en commission, amendements et questions écrites non repris.
- La liste des députés les plus présents sur un thème dépend de leur rôle (rapporteur, orateur du groupe), pas de leur influence.
