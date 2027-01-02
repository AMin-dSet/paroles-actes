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
| Couverture vérifiée | 16e législature : 4 106 scrutins du 2022-07-11 au 2024-06-07 ; 17e : 10 362 scrutins du 2024-10-08 au 2026-12-04 ; 2 122 880 votes nominatifs au total (vérifié le 2026-12-05). Les deux législatures sont chargées ensemble (`make ingest`) ; la cohésion et l'accord entre groupes portent sur une seule législature à la fois (variable dbt `legislature_votes`, 17 par défaut) |
| Script | `ingestion/votes/an_scrutins.py` (option `--legislatures`, défaut 16,17) → tables `raw_an_scrutins`, `raw_an_votes` |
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
| Modèles dbt | `stg_an__groupes`, `int_an__groupes`, `stg_an__acteurs`, `stg_an__mandats`, `int_personnes`, `int_elus`, `int_elus__sieges` |

**À savoir**
- Contient tous les mandats de la législature, y compris les groupes dissous ou renommés : 14 groupes au 2026-11-30, dont « À Droite » (juillet à septembre 2024), l'UDR (`PO847173`, septembre 2024 à septembre 2025) et l'« Union des droites pour la République » (`PO872880`, depuis septembre 2025).
- L'export AMO10 (députés en exercice) omet les groupes disparus. L'export historique AMO30 (tous les acteurs depuis la XIe législature, chemin `repository/17/amo/tous_acteurs_mandats_organes_xi_legislature/`, page https://data.assemblee-nationale.fr/acteurs/historique-des-deputes) sera utile pour comparer plusieurs législatures.
- **Personnes et mandats** (ajout du 2026-12-03) : le même fichier AMO20 fournit aussi `raw_an_acteurs` (1 131 personnes : députés, sénateurs et membres du gouvernement de la législature, anciens compris), `raw_an_mandats` et `raw_an_organes_tous` (partis, gouvernement, Sénat, commissions). Les modèles `stg_an__acteurs` et `stg_an__mandats` s'appuient dessus, et ces personnes servent à la détection des noms dans les médias ([docs/methodologie/mentions_personnes.md](methodologie/mentions_personnes.md)).
- **Circonscriptions** (ajout du 2026-12-27) : `raw_an_mandats` garde le département et le numéro de circonscription des mandats de député.
- **Date de début d'un siège** : souvent celle des élections générales, même pour un suppléant, un élu de partielle ou un ministre revenu siéger plus tard. `int_elus__sieges` la corrige par la date d'entrée dans un groupe. Méthode : [elus.md](methodologie/elus.md).
- **Parti déclaré** (ajout du 2026-12-31) : les mandats de type `PARPOL` donnent le parti auquel chaque député se rattache pour le financement public, une fois par an (dernière déclaration : décembre 2026). Un député en cours de mandat peut ne pas en avoir. Méthode : [partis.md](methodologie/partis.md).

## Assemblée nationale : comptes rendus des séances

| Champ | Valeur |
|---|---|
| Producteur | Assemblée nationale |
| Page | https://data.assemblee-nationale.fr/travaux-parlementaires/debats |
| Fichier | `repository/{législature}/vp/syceronbrut/syseron.xml.zip` (un XML par séance, format Syceron) |
| Licence | Licence Ouverte / Open Licence (Etalab) |
| Fréquence | quotidienne ; le compte rendu d'une séance récente est d'abord provisoire (`etat`), puis complet |
| Couverture vérifiée | 16e et 17e législatures (chargées ensemble, colonne `legislature`) : 1 295 séances de juin 2022 à décembre 2026, 713 610 paragraphes (vérifié le 2026-12-05) ; 17e seule : 688 séances, 375 170 paragraphes |
| Script | `make debats` (`ingestion/debats/an_comptes_rendus.py`) → tables `raw_an_cr_seances`, `raw_an_cr_points`, `raw_an_cr_interventions`, `raw_an_cr_amendements` ; archive datée dans `data/raw/an_debats/` |
| Modèles dbt | `stg_an__cr_seances`, `stg_an__cr_points`, `stg_an__cr_interventions`, `stg_an__cr_amendements`, `int_an__cr_orateurs` (rôle et groupe à la date), lien avec les scrutins : `int_an__scrutins_debats`, `mart_an_paroles_votes_amendements` ([fiche](methodologie/paroles_votes_amendements.md)) |

- Le sommaire de chaque séance liste les amendements discutés ; chaque lien pointe vers le paragraphe où commence la discussion de l'amendement (28 594 amendements, dont 23 860 avec ce paragraphe ; un lien peut regrouper plusieurs amendements identiques). Les scrutins portent le même identifiant de séance (`seance_ref`) que les comptes rendus.
- Chaque paragraphe porte l'identifiant AMO de l'orateur (`id_acteur`, le même que `int_personnes`), son mandat du moment (`id_mandat`), sa qualité (rapporteur, ministre…), le type de prise de parole (`code_grammaire` : intervention, interruption, annonce de scrutin…) et le point de l'ordre du jour, relié au titre du texte en discussion et à son numéro.
- Les didascalies (« Applaudissements sur les bancs du groupe EcoS », « Exclamations ») sont séparées du texte : ce sont les mots des rédacteurs du compte rendu, pas de l'orateur.
- Orateurs sans fiche : `PA0` (interventions collectives, « Plusieurs députés du groupe RN »), identifiants négatifs (personnes extérieures entendues en séance). Anomalie de la source : François Bayrou comme Premier ministre apparaît sous un identifiant négatif (43 paragraphes) alors qu'il a la fiche `PA410`.
- Le groupe d'un orateur est pris **à la date de la séance** (`int_an__cr_orateurs`, mandats de groupe d'AMO20), pas dans `int_personnes`, qui donne le groupe le plus récent et rattache les ministres sénateurs à leur groupe du Sénat. La présidence de séance (117 569 paragraphes au nom du député qui préside) est un rôle à part, jamais compté comme parole d'un groupe.

## Discours publics (vie-publique.fr, DILA) : métadonnées

| Champ | Valeur |
|---|---|
| Producteur | Direction de l'information légale et administrative (DILA) |
| Page | https://www.data.gouv.fr/datasets/metadonnees-des-discours-publics-de-vie-publique-fr |
| Fichier | `vp_discours.json` (fichier complet, mis à jour chaque jour, 242 Mo) |
| Licence | Licence Ouverte v2.0 ; citer la DILA, l'URL de téléchargement, le nom et la date du fichier |
| Couverture vérifiée | 154 195 documents de 1959 à 2026-12-17 (publication du 2026-12-19, vérifié le 2026-12-24) |
| Script | `make discours` (`ingestion/discours/dila_discours.py`) → tables `raw_dila_discours`, `raw_dila_intervenants` ; fichier daté dans `data/raw/dila/` |
| Mise à jour automatique | `ingestion/mise_a_jour.py` demande au serveur la date de publication (en-tête `Last-Modified`) et ne télécharge que si elle a changé. Le fichier de la publication précédente téléchargé par ce script (`vp_discours_publie_*.json`) est supprimé, car le nouveau est complet ; ceux de `make discours` sont gardés |
| Modèles dbt | `stg_dila__discours`, `stg_dila__intervenants`, `int_dila__discours_personnes` |

- **Métadonnées seulement** : titre (très descriptif : « Interview de M. X, ministre…, à France Inter le …, sur … »), date, type (déclaration, interview, conférence de presse, communiqué), émetteur, média, thèmes et descripteurs indexés à la main, URL. Le texte intégral n'est que sur vie-publique.fr, qui refuse les clients automatiques (cookie anti-robot et redirection JavaScript, constaté le 2026-12-04) : il n'est pas collecté. Pour l'obtenir, écrire à la DILA (donnees-dila@dila.gouv.fr).
- **Asymétrie** : depuis avril 2022, la collection ne suit plus que l'exécutif (Président, gouvernement, Premier ministre, Affaires étrangères). Les partis (21 777 documents de 1979 à 2022) et les syndicats ne sont plus couverts. Utile pour la parole du gouvernement (1 473 interviews dans les médias depuis juin 2024), pas pour comparer les camps.
- Clé : le numéro de page vie-publique tiré de l'URL (toujours présent et unique). Le champ `id` de la DILA manque pour 211 documents et 104 identifiants sont partagés par deux documents.
- Rapprochement avec `int_personnes` par le nom complet normalisé, journalistes exclus : 4 456 intervenants sur 4 700 depuis juin 2024.
- **Doublons avec la séance** : 586 documents (6 % depuis juin 2022) sont des prises de parole en séance publique de l'Assemblée, déjà dans les comptes rendus. `int_dila__doublons_seance` les repère (titre ou circonstance nommant l'Assemblée, hors auditions, intervenant présent en séance ce jour-là) et `int_corpus_documents` les retire de la source exécutif. Le repérage dépend des comptes rendus chargés : une prise de parole postérieure à la dernière séance publiée reste comptée jusqu'à la publication du compte rendu. Voir [themes_periodes.md](methodologie/themes_periodes.md).
- **Membres du gouvernement** : les mandats « Gouvernement » d'AMO20 démarrent quelques jours après la nomination, s'arrêtent pendant les gouvernements démissionnaires et oublient quelques ministres (Sabrina Agresti-Roubache, Isabelle Lonvis-Rome) ; `int_executif__membres` les complète par les ministres de vie-publique.fr.
- **Fonction de l'orateur dans le titre** (« Déclaration de Mme X, ministre de l'agriculture…, sur … ») : retirée du texte comparé aux motifs (`int_corpus_documents`), sinon un document compte dans le thème du portefeuille de son auteur. Voir [themes_periodes.md](methodologie/themes_periodes.md).
- **Titres tronqués** par la source vers 250 caractères (2 489 documents depuis juin 2022 ; toujours le cas dans le fichier du 19 décembre 2026) ; la spécification de la DILA n'annonce aucune limite. Décision du 2026-12-24 : on fait sans les titres complets, les descripteurs compensent en partie. Résumé (`resume`) presque jamais rempli (9 documents).

## Lois : dossiers législatifs et Journal officiel

| Champ | Valeur |
|---|---|
| Producteurs | Assemblée nationale (dossiers législatifs) ; DILA (dossiers de Légifrance « DOLE », Journal officiel « JORF ») |
| Pages | https://data.assemblee-nationale.fr/travaux-parlementaires/dossiers-legislatifs ; https://echanges.dila.gouv.fr/OPENDATA/ |
| Licences | Licence Ouverte (Assemblée) ; Licence Ouverte v2.0 (DILA) |
| Couverture vérifiée | 6 284 dossiers dont 306 lois ; 1 258 lois dans DOLE (vérifié le 2026-12-24) |
| Scripts | `make lois` : `ingestion/lois/an_dossiers.py` → `raw_an_dossiers`, `raw_an_dossiers_actes`, `raw_an_propositions` ; `ingestion/lois/lois_publiees.py` → `raw_lois_dole`, `raw_lois_jo` |
| Modèles dbt | `stg_lois__*`, `int_lois*`, `mart_lois*` |

- **Propositions des députés** (ajout du 2026-12-27) : la même archive contient les textes déposés. `raw_an_propositions` en garde 4 384 (propositions de loi et de résolution, 16e et 17e législatures), avec premiers signataires et cosignataires, sans les signatures retirées ni les textes du Sénat. Méthode : [elus.md](methodologie/elus.md).
- **DOLE** : une archive complète (19 Mo) puis des archives quotidiennes, conservées dans `data/raw/lois/dole/`. Une loi y entre un jour ou plus après sa publication, d'abord comme projet ou proposition.
- **JORF** : les archives quotidiennes des 10 derniers jours sont lues une fois et ne sont pas conservées ; seules les lois le sont (`data/raw/lois/jo/`). Elles contiennent aussi d'anciennes lois modifiées depuis, écartées par `int_lois`.
- **Résultats du Sénat** : l'Assemblée écrit souvent « modifié » pour une adoption sans modification ; corrigé dans `int_lois__etapes`. Méthode : [lois.md](methodologie/lois.md).

## Lois : résumés de vie-publique.fr

| Champ | Valeur |
|---|---|
| Producteur | DILA (vie-publique.fr, « Panorama des lois ») |
| Adresse | flux RSS officiel https://www.vie-publique.fr/lois-feeds.xml |
| Licence | Licence Ouverte v2.0 pour les contenus « Lois », d'après https://www.vie-publique.fr/utiliser-nos-contenus (page lue à travers un moteur de recherche le 2026-12-24, car elle refuse les clients automatiques : à relire dans un navigateur avant toute publication) |
| Contenu | les 100 derniers projets, propositions, ordonnances et lois : titre, résumé de 2 ou 3 phrases, thèmes, date, adresse |
| Couverture vérifiée | 529 textes depuis 2022, 217 lois du site sur 312 (vérifié le 2026-12-24) |
| Script | `ingestion/lois/resumes_vie_publique.py` → `raw_lois_resumes` (une ligne par version d'un résumé) |
| Modèles dbt | `stg_lois__resumes`, `int_lois__resumes`, `mart_lois` |

- **Flux seulement** : les pages du site refusent les clients automatiques (page anti-robot) et ne sont pas lues ; le flux, fait pour des programmes, est servi normalement. L'explication complète n'est donc pas reprise : la page de chaque loi y renvoie.
- **Historique** : le flux ne remonte qu'à six mois environ. Les résumés plus anciens viennent des copies de ce même flux conservées par l'[Internet Archive](https://web.archive.org/web/*/https://www.vie-publique.fr/lois-feeds.xml), une par mois disponible depuis septembre 2022 (option `--archives`, utile une seule fois). Un texte publié puis sorti du flux entre deux copies peut manquer.
- **Fichiers gardés** : `data/raw/lois/resumes/`, une copie du flux chaque fois qu'un texte y change.

## Presse : flux RSS des médias

- **Liste des médias** : `dbt/seeds/medias.csv` (70 médias au 2026-12-03 : nationaux, régionaux, radios, chaînes, presse d'opinion de tous bords, sites indépendants). Pour chacun : statut de collecte, réserve de fouille de textes et signal qui la porte, nom dans la base de propriété [mdiplo/Medias_francais](https://github.com/mdiplo/Medias_francais) (ODC-By), identifiant Media Cloud.
- **Liste des flux** : `dbt/seeds/flux_rss.csv`, plusieurs flux par média (une, politique, international, économie...), avec rubrique et statut.
- **Vérification** : `ingestion/presse/decouvrir_flux.py` lit `ingestion/presse/sites_candidats.csv`, relève les signaux juridiques (`/.well-known/tdmrep.json`, balise et en-tête HTTP `tdm-reservation`, `robots.txt` avec jokers), trouve les flux (page d'accueil, pages d'index RSS, adresses connues) et les teste. Résultat dans `data/out/` ; la mise à jour des seeds se fait à la main. À relancer régulièrement : les signaux changent (La Croix, sans réserve visible le 2026-12-01, envoie l'en-tête `tdm-reservation: 1` le 2026-12-03).
- **Collecte** : `make presse` (`ingestion/presse/rss.py`). Client identifié honnêtement (`paroles-actes/0.1`), une requête par flux, pause d'une seconde. Un site qui refuse ce client n'est pas contourné.
- **Contenu gardé** : ce que l'éditeur met dans son flux (titre, résumé, lien, auteur, catégories, dates), sans aller chercher la page de l'article. Certains flux contiennent l'article entier (LCP) : conservé tel quel en local (décision du 2026-12-03), jamais redistribué. Fichiers Parquet horodatés dans `data/raw/presse/rss/`, jamais modifiés, puis tables `raw_presse_rss_articles` et `raw_presse_rss_flux`.
- **Fréquence** : au moins une fois par jour, les flux ne gardant que leurs 10 à 250 derniers éléments. Une journée manquée est perdue.
- **Fouille de textes** : les éditeurs peuvent s'y opposer (art. L122-5-3 du CPI, art. 4 de la directive 2019/790) par `/.well-known/tdmrep.json`, une balise ou un en-tête HTTP `tdm-reservation`, ou `robots.txt`. Statut `suspendu_tdm` : opposition déclarée, média non collecté. `interdit_robots` : flux interdits par robots.txt. `bloque_robots` : site qui refuse notre client, jamais contourné. `absent` : pas de flux trouvé.
- **Bilan au 2026-12-03** : 76 flux actifs sur 32 médias. Non collectés : 21 médias réservataires (dont Le Figaro, Le Parisien, La Croix, L'Opinion, L'Express, franceinfo, TF1 Info et la plupart des quotidiens régionaux des groupes EBRA et La Dépêche), 5 dont robots.txt interdit les flux (L'Humanité, Valeurs actuelles, Ouest-France, Basta!, Contrepoints), 8 qui refusent notre client, 4 sans flux. Le corpus reste déséquilibré (télévision et presse régionale peu présentes) : à compléter par les comptages Media Cloud.
- **Dérogations (statut `ok_derogation`)** : L'Humanité (robots.txt `Disallow: */feed`, non vu le 2026-12-01 faute de gestion des jokers) et La Croix (en-tête `tdm-reservation: 1`, non vérifié le 2026-12-01) restent collectées par décision explicite de l'utilisateur (2026-12-03 : projet local, pas de redistribution). Toute publication de résultats les concernant devra être réexaminée.
- **Mise à jour automatique** : `ingestion/mise_a_jour.py`, tâche Windows enregistrée par `scripts/planifier_mise_a_jour.ps1` : 3 min après l’ouverture de session (pour laisser le réseau monter), puis toutes les 12 h tant que la session reste ouverte, seulement avec une connexion réseau. Flux RSS au plus une fois par 6 h ; discours de l’exécutif, comptes rendus, scrutins et dossiers de la 17e législature quand leur date de publication a changé ; portraits et logos une fois par semaine ; puis `dbt build` et le site une seule fois. Une étape en échec est refaite au lancement suivant ; si `dbt build` échoue, le site garde sa version précédente. Journal dans `data/logs/mise_a_jour_<date>.log`.
- **Archives de l’Assemblée : seulement les nouveautés.** L’Assemblée republie ses archives entières plusieurs fois par jour, même sans rien de nouveau. `ingestion/common/archive_publiee.py` lit d’abord la table de l’archive (nom et somme de contrôle de chaque fichier, à la fin du ZIP), la compare à la copie locale, puis ne télécharge que les fichiers nouveaux ou modifiés : pour les comptes rendus, 2,9 Mo au lieu de 66 entre l’archive du 4 et celle du 26 décembre 2026. La copie est vérifiée en entier avant de remplacer l’ancienne. L’archive est téléchargée en entier s’il n’y a pas encore de copie, si la copie est abîmée, si plus de la moitié a changé ou si le serveur ne le permet pas. Une archive au contenu identique n’est pas rechargée dans la base, sauf si le script de chargement a changé. Après un chargement à la main d’autres fichiers (`make ingest`…), `python ingestion/mise_a_jour.py --forcer votes` recharge les derniers.

## Presse : comptages Media Cloud

- **Source** : API de recherche de [Media Cloud](https://search.mediacloud.org) (compte personnel, clé `MEDIACLOUD_API_KEY` dans `.env`). Index du texte intégral d'articles en ligne, maintenu par des universités (MIT, UMass Amherst, Northeastern).
- **Ce qu'on récupère** : uniquement des **nombres d'articles par jour** pour une expression, par média (`ss`) ou pour la collection « France - National » (id 34412146, 343 sources), avec le nombre total d'articles du périmètre ce jour-là. Aucun texte, aucune liste d'articles. Cela couvre aussi les médias exclus de la collecte RSS, sans copie de leurs contenus.
- **Collecte** : `ingestion/presse/mediacloud.py --expression "…" --debut AAAA-MM-JJ --fin AAAA-MM-JJ`. Table `raw_mediacloud_comptages`, puis `stg_mediacloud__comptages` (dernière collecte par jour) et `int_mediacloud__comptages_semaine` (part des articles de la semaine).
- **Limite de requêtes** : environ une requête toutes les 20 à 30 secondes (réponse 429 au-delà). Le script attend et réessaie. Une expression sur 29 médias prend environ 15 minutes.
- **Piège de l'élision** (testé le 2026-12-02) : l'index ne sépare pas « l' », « d' », « qu' » du mot suivant, et l'apostrophe droite (') et l'apostrophe typographique (’) donnent des mots différents. Sur 3 mois, « Assemblée nationale » seul trouve 301 articles, contre 3 940 pour « l'Assemblée nationale » et 4 970 pour « l’Assemblée nationale ». Le script ajoute donc toujours les formes élidées (`variantes()`, testée dans `tests/test_mediacloud.py`). La recherche est sensible aux accents (« assemblee nationale » : 0).
- **Champs** : par défaut le texte intégral (`text_content`) ; `article_title:` pour le titre seul (`title:` ne renvoie rien).
- **Couverture inégale** : le volume d'articles indexés varie fortement d'un média à l'autre et dans le temps, et l'indicateur « articles par semaine » de l'annuaire Media Cloud est parfois périmé. On ne compare donc jamais des nombres bruts mais la part des articles du média (`part_articles`), et seulement pour les semaines complètes d'au moins `min_articles_semaine` articles (variable dbt, 100 par défaut).
- **Licence** : conditions d'utilisation de Media Cloud, à relire avant toute publication (citation de la source au minimum).

## Réseaux sociaux : Bluesky (pilote)

- **Source** : AppView publique de Bluesky, `https://public.api.bsky.app/xrpc` (`app.bsky.actor.getProfile(s)`, `app.bsky.feed.getAuthorFeed`), sans authentification. C'est le point d'accès que Bluesky demande aux développeurs d'utiliser pour les usages « public web », avec des limites de débit « généreuses » ([documentation des limites](https://github.com/bluesky-social/bsky-docs/blob/main/docs/advanced-guides/rate-limits.md)). Client identifié (`paroles-actes/0.1 (+url du dépôt)`), 0,2 s entre deux requêtes.
- **Liste des comptes** : `dbt/seeds/comptes_bluesky.csv`, identifiés par leur DID, stable alors que le pseudo peut changer. Choix et biais : [corpus/comptes_bluesky.md](methodologie/corpus/comptes_bluesky.md).
- **Recherche de comptes** : `make comptes-bluesky` (`ingestion/reseaux/decouvrir_comptes_bluesky.py`) interroge [Wikidata](https://query.wikidata.org) (CC0) : identifiant Bluesky (P12361) des parlementaires (Assemblée P4123, Sénat P1808, Parlement européen P1186) et des partis. Il vérifie chaque compte dans l'API et écrit `data/out/comptes_bluesky_candidats.csv`. Le seed se met à jour à la main.
- **Collecte** : `make bluesky` (`ingestion/reseaux/bluesky.py`). Pour chaque compte : le profil, puis tout le fil de l'auteur (`posts_with_replies`), dont on garde les posts écrits par le compte (réponses comprises). Les republications sont écartées : c'est le contenu de quelqu'un d'autre.
- **Suppressions** : un **seul instantané par compte**, réécrit à chaque collecte (`data/raw/reseaux/bluesky/posts/<did>.parquet`). Un post supprimé par son auteur disparaît donc de nos fichiers à la collecte suivante. Le journal des collectes (`collectes/`) ne garde aucun contenu. Un compte supprimé ou désactivé, ou retiré du seed (`statut_collecte` autre que `ok`), voit tous ses posts effacés. Cela répond à la règle des [Developer Guidelines](https://github.com/bluesky-social/bsky-docs/blob/main/docs/support/developer-guidelines.md) : « All services must have a method for deleting content a user has requested to be deleted ».
- **Contenu gardé** : texte, date, langues, réponse à quel post, post cité, lien externe, type de média joint (pas les images), compteurs publics. Rien sur les abonnés, pas les réponses des autres utilisateurs.
- **Dates** : la date d'un post est fixée par l'application de l'auteur et peut être antidatée, par exemple pour une archive importée de X. `importe_probable` signale un post indexé plus de 7 jours après sa date : sa date est celle de l'énoncé, pas celle de sa publication sur Bluesky.
- **Modèles dbt** : `stg_bluesky__posts`, `stg_bluesky__comptes`. Les posts entrent dans le corpus commun (`int_corpus_documents`, source `bluesky`, avec le groupe du jour pour un député), donc dans les thèmes par période et dans la file de codage des positions.
- **Conditions** : [conditions d'utilisation](https://bsky.social/about/support/tos) (« Bluesky does not control how others may use your Content » ; rien n'y interdit la recherche) et Developer Guidelines (pas d'interactions automatisées ; méthode de suppression ; coordonnées publiques à jour, y compris une adresse électronique, à ajouter au dépôt avant toute publication). Données personnelles : comptes de personnalités publiques et de partis, posts publics, finalité de recherche d'intérêt public ; minimisation et suppression comme ci-dessus.

## Influence : chaînes YouTube

- **Source** : [API YouTube Data v3](https://developers.google.com/youtube/v3) (clé `YOUTUBE_API_KEY` dans `.env`), seule voie d'accès utilisée : pas de lecture des pages youtube.com.
- **Liste des chaînes** : `dbt/seeds/chaines_youtube.csv` (145 chaînes au 2026-12-03 : personnalités, partis, Élysée, radios, médias en ligne, créateurs ; colonnes `type_acteur` et `personne_id`). On y colle l'URL de la chaîne ; `python ingestion/influence/youtube.py --resoudre` complète l'identifiant (`UC…`), le handle et le nom. Choix et biais de la liste : [corpus/chaines_youtube.md](methodologie/corpus/chaines_youtube.md).
- **Recherche de chaînes** : `make chaines` (`ingestion/influence/decouvrir_chaines.py`) interroge [Wikidata](https://query.wikidata.org) (CC0) : chaîne YouTube (P2397) des élus (identifiants Assemblée P4123, Sénat P1808, Parlement européen P1186), des partis et des médias français (radios, télévisions, journaux, magazines). Il vérifie chaque chaîne dans l'API (1 unité pour 50 chaînes) et écrit `data/out/chaines_candidates.csv`, avec `deja_suivie` et le `personne_id` retrouvé. Le seed se met à jour à la main. Lacunes constatées : Wikidata ignorait RTL, franceinfo et les chaînes de Glucksmann et Tondelier, et renseigne mieux les députés LFI que les autres.
- **Collecte** : `make youtube` (`ingestion/influence/youtube.py`, option `--depuis`, par défaut le 2024-06-09, jour de la dissolution). Pour chaque chaîne : fiche de la chaîne, liste des vidéos par la playlist « uploads », puis détail des vidéos par lots de 50. La collecte est incrémentale : pour une chaîne déjà en base, on ne relit que les vidéos publiées depuis sa dernière vidéo connue, moins 30 jours (ce qui rafraîchit leurs compteurs) ; une nouvelle chaîne, ou l'option `--complet`, est lue depuis le 2024-06-09. Chaque collecte est enregistrée : fichiers Parquet horodatés dans `data/raw/influence/youtube/`, puis tables `raw_youtube_chaines`, `raw_youtube_videos`, `raw_youtube_collectes`.
- **Contenu gardé** : ce que la chaîne publie (titre, description, mots-clés, durée, date, langue, sujets Wikipédia attribués par YouTube) et les compteurs publics (vues, likes, nombre de commentaires, abonnés), plus la case « communication commerciale » déclarée par la chaîne. Rien sur les spectateurs, pas le texte des commentaires, pas de transcription (l'API ne donne les sous-titres qu'au propriétaire de la chaîne).
- **Quota** : 10 000 unités par jour et par clé. La lecture coûte 1 unité par appel, la recherche (`search`) 100. Une collecte complète des 80 premières chaînes (57 556 vidéos depuis le 2024-06-09) coûte environ 2 450 unités ; en mode incrémental, une chaîne coûte quelques unités (8 pour Le Monde Moderne). La première collecte des grandes radios (RTL 90 000 vidéos, Europe 1 183 000) peut demander plusieurs jours ; la recherche de chaînes du 2026-12-03 (53 requêtes) en a coûté environ 5 350. Ne pas chercher et collecter le même jour au-delà de ce volume.
- **Fréquence** : sans urgence, rien n'est perdu entre deux collectes (l'historique reste disponible) ; une collecte par semaine suffit pour suivre l'évolution des compteurs. Une vidéo supprimée ou rendue privée disparaît des collectes suivantes mais reste dans les fichiers bruts.
- **Shorts** : l'API ne les signale pas. `format_court` (durée de 180 s au plus) est une approximation.
- **Modèles dbt** : `stg_youtube__chaines`, `stg_youtube__videos` (dernier état connu), `int_youtube__mentions` (personnalités citées, voir [mentions_personnes.md](methodologie/mentions_personnes.md)).
- **Inspiration** : le collecteur YouTube de l'[Observatoire des pratiques de l'influence](https://github.com/dataforgoodfr/14_ObservatoirePratiqueInfluence) (Data For Good et Paye ton influence, licence MIT) : même parcours par la playlist « uploads » et mêmes tables chaînes / vidéos. Aucun code ni donnée n'en est repris ; ce projet porte sur les partenariats commerciaux, pas sur la politique.
- **Conditions** : [conditions des services d'API YouTube](https://developers.google.com/youtube/terms/api-services-terms-of-service) (pas de republication de données périmées, suppression des données sur demande), à relire avant toute publication.

## Portraits et logos

| Champ | Valeur |
|---|---|
| Source | [Wikimedia Commons](https://commons.wikimedia.org), images choisies par [Wikidata](https://query.wikidata.org) (CC0) ou à la main |
| Licences | propres à chaque fichier : Creative Commons BY et BY-SA, CC0, domaine public, Licence Ouverte, avis juridique du Parlement européen |
| Couverture vérifiée | 1 079 personnes du site sur 1 425, dont 94 % des députés en fonction ; 13 groupes et 17 partis (vérifié le 2026-12-25) |
| Script | `make images` : `ingestion/images/wikimedia.py` → `raw_images` et `data/raw/images/` (copies réduites) |
| Modèle dbt | `stg_images` ; choix faits à la main dans `dbt/seeds/images_choisies.csv` |

- **Pas les portraits de l'Assemblée** : ses [informations sur le site](https://www.assemblee-nationale.fr/dyn/info-site) interdisent de reproduire ses photographies sans accord préalable (page lue le 2026-12-25).
- **À qui est la photo** : un député est retrouvé par son numéro à l'Assemblée (propriété P4123 de Wikidata), et son nom de famille est comparé. Un sénateur ou un ministre sans numéro l'est par sa date de naissance et son nom de famille entier ; si deux personnalités correspondent, aucune n'est prise. Les autres sont choisis à la main. S'il y a plusieurs photos, la plus récente est gardée.
- **Relecture** : toutes les photos ont été regardées le 2026-12-25. Quatre ont été remplacées (l'une montrait Ban Ki-moon à la place de l'élu) et trois retirées, car on n'y voit pas la personne (ligne sans fichier dans le seed). Les photos arrivées depuis ne sont pas relues.
- **Licence** : un fichier sans licence libre reconnue n'est pas pris. L'auteur et la licence sont affichés dans l'infobulle quand elle porte l'image ; la page `credits.html` les donne tous, avec le lien vers le fichier d'origine. Les images sont réduites, et recadrées à l'affichage seulement.
- **Logos** : une licence libre porte sur le droit d'auteur, pas sur la marque ; le logo sert seulement à reconnaître le groupe. Le PS, le groupe GDR et les groupes du Sénat n'ont pas de logo sous licence libre : leur sigle le remplace. Un groupe sans logo libre prend celui de son parti principal, et la légende le dit.
- **Requêtes** : client nommé selon la [politique de Wikimedia](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy), deux téléchargements à la fois, seulement les images nouvelles. La mise à jour automatique le relance une fois par semaine.

## Image de la page « Lois »

- **Œuvre** : Philipp Foltz (mort en 1877), *L'Oraison funèbre de Périclès* (*Perikles hält die Leichenrede*), 1852. Domaine public : l'auteur est mort depuis plus de 70 ans.
- **Reproduction** : [Standard Ebooks](https://standardebooks.org/artworks/philipp-foltz/pericles-funeral-oration), 2 583 × 2 100, qui la rattache à une reproduction imprimée en 1899. Récupérée le 2026-12-24. Aussi sur [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Discurso_funebre_pericles.PNG), en plus petit, avec la mention « Public domain ».
- **Fichiers** : `site/images/pericles-1280.webp` et `pericles-2560.webp`, les 80 % supérieurs du tableau, sans autre retouche.
- **Ce que la scène montre** : un discours de Périclès aux Athéniens, imaginé au XIXe siècle. C'est une illustration, pas un document sur le vote des lois à Athènes.

## Fils de lois : pages lues pour rédiger

Les résumés des fils ne viennent pas d'une collecte automatique : chaque page est lue une fois, puis citée à côté du texte (`dbt/seeds/fils*.csv`, méthode : [fils.md](methodologie/fils.md)). Pour l'eau agricole :

- **Textes officiels** : lois adoptées et rapports (Sénat), décisions du Conseil constitutionnel, code de l'environnement, loi de 1992 et décret de 2024 (AIDA, Ineris), loi montagne de 2016 (copie du Journal officiel, Arcep), cour administrative d'appel de Bordeaux, Élysée, compte rendu et dossiers de l'Assemblée.
- **Presse** : Réussir, Actu-Environnement, Localtis, Public Sénat, eNiort. Seuls le lien et un résumé écrit pour le site sont gardés, jamais le texte de l'article.

## Sources prévues (non encore ingérées)

| Source | Usage | Licence | Statut |
|---|---|---|---|
| Open data du Sénat | votes du Sénat | à vérifier | à faire |
| NosDéputés.fr (Regards Citoyens) | contrôle croisé des votes, historique des groupes | ODbL (à vérifier) | à faire |
| Wikidata | identifiants, partis, liens personnes / organisations | CC0 | à faire |
| Bluesky (API publique) | comptes de personnalités et de créateurs | conditions de l'API | à faire |
