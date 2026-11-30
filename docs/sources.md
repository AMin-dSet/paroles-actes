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
- Le type de scrutin (amendement, article, ensemble…) n'est pas un champ de la source : il est déduit du titre par les règles de `dbt/seeds/an_regles_type_scrutin.csv` (modèle `int_an__scrutins_types`).
- Le vote est ventilé par groupe au moment du scrutin (`groupe_ref`) : un député qui change de groupe apparaît sous ses groupes successifs.
- Les mises au point (corrections de vote annoncées après le scrutin) ne changent pas le résultat officiel ; leur présence dans les données reste à vérifier.
- Un code `PO0` apparaît sur 14 scrutins : ce n'est pas un groupe mais l'absence de ventilation par groupe (tous les votants du scrutin y sont rangés). Exclu des indicateurs de groupe.
- Motions de censure : seuls les votes « pour » sont enregistrés.

## Assemblée nationale : députés, mandats et groupes (AMO20)

| Champ | Valeur |
|---|---|
| Producteur | Assemblée nationale |
| Page | https://data.assemblee-nationale.fr (rubrique Acteurs) |
| Fichier | `repository/{législature}/amo/deputes_senateurs_ministres_legislature/AMO20_dep_sen_min_tous_mandats_et_organes.json.zip` |
| Licence | Licence Ouverte / Open Licence (Etalab) |
| Fréquence | quotidienne |
| Script | `ingestion/votes/an_scrutins.py` → table `raw_an_organes` |
| Modèles dbt | `stg_an__groupes`, `int_an__groupes` |

**À savoir**
- Contient tous les mandats de la législature, y compris les groupes dissous ou renommés : 14 groupes au 2026-11-30, dont « À Droite » (juillet à septembre 2024), l'UDR (`PO847173`, septembre 2024 à septembre 2025) et l'« Union des droites pour la République » (`PO872880`, depuis septembre 2025).
- L'export AMO10 (députés en exercice) omet les groupes disparus. L'export historique AMO30 (tous les acteurs depuis la XIe législature, chemin `repository/17/amo/tous_acteurs_mandats_organes_xi_legislature/`, page https://data.assemblee-nationale.fr/acteurs/historique-des-deputes) sera utile pour comparer plusieurs législatures.

## Sources prévues (non encore ingérées)

| Source | Usage | Licence | Statut |
|---|---|---|---|
| Open data du Sénat | votes du Sénat | à vérifier | à faire |
| Comptes rendus des séances (AN) | débats, prises de parole | Licence Ouverte | à faire |
| NosDéputés.fr (Regards Citoyens) | contrôle croisé des votes, historique des groupes | ODbL (à vérifier) | à faire |
| Wikidata | identifiants, partis, liens personnes / organisations | CC0 | à faire |
| Flux RSS de médias | titres, résumés, liens (métadonnées uniquement) | droits des éditeurs : pas de redistribution du texte | à faire |
| Data For Good, ObservatoirePratiqueInfluence | influenceurs | à vérifier | à faire |
