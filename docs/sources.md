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
| Script | `ingestion/votes/an_scrutins.py` → tables `raw_an_organes`, `raw_an_organes_tous`, `raw_an_acteurs`, `raw_an_mandats` |
| Modèles dbt | `stg_an__groupes`, `int_an__groupes`, `stg_an__acteurs`, `stg_an__mandats`, `int_personnes` |

**À savoir**
- Contient tous les mandats de la législature, y compris les groupes dissous ou renommés : 14 groupes au 2026-11-30, dont « À Droite » (juillet à septembre 2024), l'UDR (`PO847173`, septembre 2024 à septembre 2025) et l'« Union des droites pour la République » (`PO872880`, depuis septembre 2025).
- L'export AMO10 (députés en exercice) omet les groupes disparus. L'export historique AMO30 (tous les acteurs depuis la XIe législature, chemin `repository/17/amo/tous_acteurs_mandats_organes_xi_legislature/`, page https://data.assemblee-nationale.fr/acteurs/historique-des-deputes) sera utile pour comparer plusieurs législatures.
- **Personnes et mandats** (ajout du 2026-12-03) : le même fichier AMO20 fournit aussi `raw_an_acteurs` (1 131 personnes : députés, sénateurs et membres du gouvernement de la législature, anciens compris), `raw_an_mandats` et `raw_an_organes_tous` (partis, gouvernement, Sénat, commissions). Les modèles `stg_an__acteurs` et `stg_an__mandats` s'appuient dessus, et ces personnes servent à la détection des noms dans les médias ([docs/methodologie/mentions_personnes.md](methodologie/mentions_personnes.md)).

## Presse : flux RSS des médias

- **Liste des médias** : `dbt/seeds/medias.csv` (29 médias, vérifiés le 2026-12-01). Pour chacun : flux retenu et périmètre (politique, une, tout), statut du flux, réserve de fouille de textes, nom dans la base de propriété [mdiplo/Medias_francais](https://github.com/mdiplo/Medias_francais) (ODC-By), identifiant Media Cloud.
- **Collecte** : `make presse` (`ingestion/presse/rss.py`). Client identifié honnêtement (`paroles-actes/0.1`), une requête par flux, pause d'une seconde. Un site qui refuse ce client n'est pas contourné.
- **Contenu gardé** : ce que l'éditeur met dans son flux (titre, résumé, lien, auteur, catégories, dates), sans aller chercher la page de l'article. Certains flux contiennent l'article entier (LCP) : conservé tel quel en local (décision du 2026-12-03), jamais redistribué. Fichiers Parquet horodatés dans `data/raw/presse/rss/`, jamais modifiés, puis tables `raw_presse_rss_articles` et `raw_presse_rss_flux`.
- **Fréquence** : au moins une fois par jour, les flux ne gardant que leurs 10 à 250 derniers éléments. Une journée manquée est perdue.
- **Fouille de textes** : les éditeurs peuvent s'y opposer (art. L122-5-3 du CPI, art. 4 de la directive 2019/790) par `/.well-known/tdmrep.json`, une balise `tdm-reservation` ou `robots.txt`. Statut `suspendu_tdm` : opposition déclarée, média non collecté. `interdit_robots` : flux interdit aux robots. `bloque_robots` : site qui refuse notre client, position non lisible. Le 2026-12-01, 14 flux sur 29 sont collectés ; plusieurs titres de droite (Le Figaro, L'Opinion, Valeurs actuelles) en sont absents, ce qui déséquilibre le corpus.

## Presse : comptages Media Cloud

- **Source** : API de recherche de [Media Cloud](https://search.mediacloud.org) (compte personnel, clé `MEDIACLOUD_API_KEY` dans `.env`). Index du texte intégral d'articles en ligne, maintenu par des universités (MIT, UMass Amherst, Northeastern).
- **Ce qu'on récupère** : uniquement des **nombres d'articles par jour** pour une expression, par média (`ss`) ou pour la collection « France - National » (id 34412146, 343 sources), avec le nombre total d'articles du périmètre ce jour-là. Aucun texte, aucune liste d'articles. Cela couvre aussi les médias exclus de la collecte RSS, sans copie de leurs contenus.
- **Collecte** : `ingestion/presse/mediacloud.py --expression "…" --debut AAAA-MM-JJ --fin AAAA-MM-JJ`. Table `raw_mediacloud_comptages`, puis `stg_mediacloud__comptages` (dernière collecte par jour) et `int_mediacloud__comptages_semaine` (part des articles de la semaine).
- **Limite de requêtes** : environ une requête toutes les 20 à 30 secondes (réponse 429 au-delà). Le script attend et réessaie. Une expression sur 29 médias prend environ 15 minutes.
- **Piège de l'élision** (testé le 2026-12-02) : l'index ne sépare pas « l' », « d' », « qu' » du mot suivant, et l'apostrophe droite (') et l'apostrophe typographique (’) donnent des mots différents. Sur 3 mois, « Assemblée nationale » seul trouve 301 articles, contre 3 940 pour « l'Assemblée nationale » et 4 970 pour « l’Assemblée nationale ». Le script ajoute donc toujours les formes élidées (`variantes()`, testée dans `tests/test_mediacloud.py`). La recherche est sensible aux accents (« assemblee nationale » : 0).
- **Champs** : par défaut le texte intégral (`text_content`) ; `article_title:` pour le titre seul (`title:` ne renvoie rien).
- **Couverture inégale** : le volume d'articles indexés varie fortement d'un média à l'autre et dans le temps, et l'indicateur « articles par semaine » de l'annuaire Media Cloud est parfois périmé. On ne compare donc jamais des nombres bruts mais la part des articles du média (`part_articles`), et seulement pour les semaines complètes d'au moins `min_articles_semaine` articles (variable dbt, 100 par défaut).
- **Licence** : conditions d'utilisation de Media Cloud, à relire avant toute publication (citation de la source au minimum).

## Sources prévues (non encore ingérées)

| Source | Usage | Licence | Statut |
|---|---|---|---|
| Open data du Sénat | votes du Sénat | à vérifier | à faire |
| Comptes rendus des séances (AN) | débats, prises de parole | Licence Ouverte | à faire |
| NosDéputés.fr (Regards Citoyens) | contrôle croisé des votes, historique des groupes | ODbL (à vérifier) | à faire |
| Wikidata | identifiants, partis, liens personnes / organisations | CC0 | à faire |
| Data For Good, ObservatoirePratiqueInfluence | influenceurs | à vérifier | à faire |
