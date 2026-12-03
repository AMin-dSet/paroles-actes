# Description de corpus : scrutins publics de l'Assemblée nationale, 17e législature

| Champ | Valeur |
|---|---|
| Question visée | Cohésion des groupes et accord entre groupes dans les votes en séance (voir la fiche [cohesion_accord_groupes.md](../cohesion_accord_groupes.md)) |
| Sources | Open data de l'Assemblée nationale : scrutins (`Scrutins.json.zip`) et organes (AMO20). Voir [docs/sources.md](../../sources.md) |
| Période | du 2024-10-08 au 2026-11-26 (dernier téléchargement : 2026-11-30) |
| Date de collecte | 2026-11-29 (scrutins), 2026-11-30 (organes AMO20) |
| Version des données | fichiers bruts horodatés dans `data/raw/` (non versionnés) |
| Volume | 10 175 scrutins, 1 500 065 votes nominatifs, 14 groupes |

## Critères d'inclusion
Tous les scrutins publics (ordinaires, solennels, motions de censure) publiés dans l'open data pour la législature.

## Critères d'exclusion
Dans les indicateurs de groupe : le code `PO0` (scrutins non ventilés par groupe) et les motions de censure (seuls les « pour » sont enregistrés). Voir la fiche indicateur.

## Biais connus
- **Production** : un scrutin public n'a lieu qu'à la demande d'un groupe, du Gouvernement ou d'une commission, ou s'il est de droit. Le corpus reflète donc d'abord les stratégies des groupes qui demandent ces scrutins (visibilité, obstruction, prise de date), pas l'ensemble des décisions de l'Assemblée. La plupart des votes ont lieu à main levée et sont absents.
- **Support** : un vote enregistré est un acte public, mais il est contraint par la discipline de groupe et la délégation de vote. Il ne donne pas accès aux raisons du vote.
- **Collecte** : le type de scrutin est déduit du titre par des règles. Les titres de la source contiennent des fautes (« amenedement », « aticle »), tolérées par les règles et contrôlées par un échantillon relu.
- **Symétrie** : tous les groupes sont traités avec les mêmes règles et les mêmes seuils. Les petits groupes (GDR, LIOT, NI, UDR) atteignent moins souvent le seuil de 3 votants : leurs indicateurs reposent sur moins de scrutins, ce qu'affichent les effectifs et les intervalles de confiance.

## Décisions et historique
- 2026-11-30 : passage de l'export AMO10 (députés en exercice) à AMO20 (tous les mandats de la législature) pour obtenir les libellés des groupes dissous ou renommés (`PO847173` = UDR 2024-2025).
