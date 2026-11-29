# Sources de données

Chaque source utilisée par le projet est décrite ici : où la trouver, sous quelle licence, à quelle fréquence elle change, et ce qu'il faut savoir avant de l'utiliser. Toute nouvelle source doit être ajoutée à ce fichier **avant** d'être ingérée.

## Assemblée nationale : scrutins publics

| Champ | Valeur |
|---|---|
| Producteur | Assemblée nationale |
| Page | https://data.assemblee-nationale.fr/travaux-parlementaires/votes |
| Fichier | `repository/{législature}/loi/scrutins/Scrutins.json.zip` (un JSON par scrutin) |
| Licence | Licence Ouverte / Open Licence (Etalab) : réutilisation libre, mention de la source obligatoire |
| Fréquence | mise à jour quotidienne pendant les sessions |
| Couverture vérifiée | 17e législature : 10 175 scrutins, 1 500 065 votes nominatifs, du 2024-10-08 au 2026-11-26 (vérifié le 2026-11-29) |
| Script | `ingestion/votes/an_scrutins.py` → tables `raw_an_scrutins`, `raw_an_votes` |
| Modèles dbt | `stg_an__scrutins`, `stg_an__votes` |

**À savoir**
- Environ 87 % des scrutins portent sur des amendements, 10 % sur des articles, 2 % sur l'ensemble d'un texte, moins de 1 % sur des motions. Les mélanger change fortement les résultats : il faut toujours préciser le type de scrutin retenu.
- `typeVote` : `SPO` (scrutin public ordinaire), `SPS` (scrutin public solennel), `MOC` (motion de censure). Seed : `dbt/seeds/an_types_vote.csv`.
- Le vote est ventilé par groupe au moment du scrutin (`groupe_ref`) : un député qui change de groupe apparaît sous ses groupes successifs.
- Les mises au point (corrections de vote annoncées après le scrutin) ne changent pas le résultat officiel ; leur présence dans les données reste à vérifier.
- Un code `PO0` apparaît sur 14 scrutins : signification à établir.

## Assemblée nationale : députés et groupes (AMO10)

| Champ | Valeur |
|---|---|
| Producteur | Assemblée nationale |
| Page | https://data.assemblee-nationale.fr/acteurs/deputes-en-exercice |
| Fichier | `repository/{législature}/amo/deputes_actifs_mandats_actifs_organes/AMO10_deputes_actifs_mandats_actifs_organes.json.zip` |
| Licence | Licence Ouverte / Open Licence (Etalab) |
| Fréquence | quotidienne |
| Script | `ingestion/votes/an_scrutins.py` → table `raw_an_organes` |
| Modèle dbt | `stg_an__groupes` |

**À savoir**
- Ne contient que les députés **en exercice** et leurs organes actifs : un groupe dissous ou renommé pendant la législature peut manquer. Au 2026-11-29, 12 groupes sur 14 ont un libellé. `PO847173` (2024-10 → 2025-07) n'en a pas : c'est probablement l'ancien identifiant du groupe UDR, à confirmer.
- L'export historique (AMO30) renvoie une erreur 404 pour la 17e législature (vérifié le 2026-11-29).

## Sources prévues (non encore ingérées)

| Source | Usage | Licence | Statut |
|---|---|---|---|
| Open data du Sénat | votes du Sénat | à vérifier | à faire |
| Comptes rendus des séances (AN) | débats, prises de parole | Licence Ouverte | à faire |
| NosDéputés.fr (Regards Citoyens) | contrôle croisé des votes, historique des groupes | ODbL (à vérifier) | à faire |
| Wikidata | identifiants, partis, liens personnes / organisations | CC0 | à faire |
| Flux RSS de médias | titres, résumés, liens (métadonnées uniquement) | droits des éditeurs : pas de redistribution du texte | à faire |
| Data For Good, ObservatoirePratiqueInfluence | influenceurs | à vérifier | à faire |
