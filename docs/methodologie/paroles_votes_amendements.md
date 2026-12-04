# Fiche indicateur : qui parle d'un amendement, et comment vote-t-il ?

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.1 |
| Modèles dbt | `int_an__cr_orateurs`, `int_an__cr_votes_annonces`, `int_an__scrutins_debats`, `mart_an_paroles_votes_amendements` |
| Contrôle | `analysis/evaluer_paroles_votes.py` |
| Dernière mise à jour | 2026-12-04 |

## 1. Question

Pour un amendement voté par scrutin public, qui en a parlé dans l'hémicycle juste avant le vote, et comment chacun a-t-il voté ? C'est le socle de la confrontation entre paroles et actes : la parole et le vote d'une même personne sur un même objet, le même jour.

## 2. Définition

Une ligne par scrutin public sur un amendement et par personne qui a pris la parole dans la **fenêtre de débat** de cet amendement : du paragraphe où commence sa discussion jusqu'à l'annonce du vote (« Je mets aux voix l'amendement n° … »). Pour chaque personne : rôle, groupe à la date de la séance, prises de parole, interruptions, mots prononcés, vote enregistré.

Ce n'est **pas une position** : on ne lit pas si l'intervention soutient ou combat l'amendement. Le mart établit seulement le lien factuel entre une prise de parole et un vote.

## 3. Corpus

Comptes rendus intégraux et scrutins publics de la 17e législature (open data de l'Assemblée, Licence Ouverte), voir [docs/sources.md](../sources.md). Au 2026-12-04 : 8 145 scrutins publics sur un amendement.

## 4. Paramètres et règles

- **Rôle de l'orateur** (`int_an__cr_orateurs`) : `presidence` (« M. le président », « Mme la présidente » : présidence de séance, exclue du mart), `gouvernement` (ministre, secrétaire d'État, Premier ministre), `commission` (rapporteur, président de commission), `depute` (autres).
- **Groupe à la date** : appartenance au groupe (mandat `GP` d'AMO20) en cours le jour de la séance, et non le groupe le plus récent.
- **Lien scrutin → débat** (`int_an__scrutins_debats`) :
  1. numéro de l'amendement voté = premier « n° » du titre du scrutin (pour un sous-amendement, c'est le sien ; pour des amendements identiques, celui du premier) ;
  2. annonce du vote dans le compte rendu de la **même séance** (`seance_ref`, identifiant commun aux deux sources) pour ce numéro ; si plusieurs annonces conviennent (nouveau vote), celle dont le nombre de votants, lu dans le résultat du compte rendu, est celui du scrutin ;
  3. début de la discussion : paragraphe vers lequel pointe le lien de l'amendement dans le sommaire de la séance, le plus récent avant l'annonce du vote.
- Les interruptions sont comptées à part (`nb_interruptions`), sans leurs mots.

## 5. Validation (2026-12-04)

- **Couverture** : 6 304 scrutins sur 8 145 (77 %) reliés à leur annonce ; pour 6 268 d'entre eux (99,4 %), le nombre de votants du compte rendu est celui du scrutin officiel ; 4 972 (61 %) ont une fenêtre de débat. Les autres : annonce rédigée autrement (numéro différent pour des amendements identiques), début de discussion absent du sommaire.
- **Test de l'auteur** (indépendant de la construction du lien) : sur 4 722 scrutins d'amendements de députés avec fenêtre, quand l'auteur nommé dans le titre a parlé, il est le premier orateur de la fenêtre dans 92 % des cas et vote pour son amendement dans 99,3 % des cas. Il fait partie des orateurs dans 62 % des cas : un amendement est souvent défendu par un cosignataire, et le nom de l'auteur est extrait du titre de façon approximative.
- **Cohérence** : les rapporteurs et présidents de commission votent contre l'amendement dans 80 % des cas (avis défavorable de la commission, fréquent) ; les ministres n'ont presque jamais de vote (ils ne siègent plus).

## 6. Limites et biais connus

- Seuls les scrutins **publics** sont couverts : la plupart des amendements sont votés à main levée, sans trace nominative.
- Fenêtre de débat : quand un sous-amendement est voté par scrutin public au milieu de la discussion de l'amendement, les échanges qui suivent ce vote ne sont pas rattachés au sous-amendement, mais ils le sont à l'amendement si celui-ci est voté ensuite.
- Un orateur peut parler d'autre chose dans la fenêtre (rappel au règlement, digression). Une interruption n'est pas une prise de position.
- « Pas de vote enregistré » ne veut pas dire « absent de l'hémicycle » : un député présent peut ne pas prendre part au vote.
- Le sens d'une intervention n'est pas lu : un orateur qui vote contre peut avoir parlé pour expliquer son opposition, ce qui est cohérent. Toute lecture d'« écart » demande d'annoter la position exprimée (étape suivante, avec un échantillon relu à la main).

## 7. Lecture recommandée

Toujours au niveau d'un scrutin ou d'une personne, avec le lien vers le compte rendu et le scrutin. Ne pas agréger en « taux de cohérence » : sans la position exprimée, le mart ne dit rien de la cohérence.

## 8. Effets de publication et rétroaction

- Risque principal : lire « a parlé puis voté contre » comme une incohérence. C'est le cas le plus fréquent et le plus normal (opposants qui expliquent leur vote, rapporteurs défavorables).
- Ne pas publier de classement des « plus bavards » ou des « absents au vote » : le temps de parole dépend du rôle (rapporteur, orateur désigné du groupe) et le vote, de l'organisation des groupes.

## 9. Historique

| Version | Date | Changement |
|---|---|---|
| 0.1 | 2026-12-04 | Première version : lien scrutin → annonce → fenêtre de débat, rôle et groupe à la date. |
