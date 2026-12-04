# Description de corpus : chaînes YouTube

| Champ | Valeur |
|---|---|
| Question visée | Qui parle de qui sur YouTube, hors des médias traditionnels ? Que disent les personnalités et les partis sur leurs propres chaînes, et quels relais (médias en ligne, créateurs) font circuler quels noms et quels thèmes ? |
| Sources | API YouTube Data v3, voir [docs/sources.md](../../sources.md#influence--chaînes-youtube) |
| Période | du 2024-06-09 (dissolution) à la date de collecte |
| Date de collecte | 2026-12-03 (plusieurs passages ; les 10 radios le lendemain, faute de quota) |
| Version des données | `data/raw/influence/youtube/2026-12-03/` |
| Volume | 145 chaînes dans le seed, 133 actives ; 123 collectées au 2026-12-03, 66 858 vidéos |

## Composition (2026-12-03)

| Type (`type_acteur`) | Dans le seed | Actives | Vidéos collectées | Exemples |
|---|---|---|---|---|
| `personnalite` | 65 | 54 | 14 539 | Macron, Attal, É. Philippe, Retailleau, Bergé, Le Pen, Bardella, Ciotti, Zemmour, Knafo, Maréchal, de Villiers, Philippot, Dupont-Aignan, Asselineau, Mélenchon, Panot, Aubry, Ruffin, Autain, Tondelier, Arthaud… |
| `parti` | 21 | 21 | 8 673 | LFI, RN, LR, PS, Les Écologistes, Renaissance, PCF, LO, NPA, UDR, Génération·s, GRS, Révolution permanente, Parti de la France… |
| `media` | 38 | 38 | 37 937 (radios pas encore collectées) | radios (France Inter, franceinfo, France Culture, RTL, Europe 1, RMC, Sud Radio, RFI, Radio Courtoisie, Radio Classique, Radio Nova), Frontières, Franc-Tireur, Le Média, Blast, Mediapart, VA Plus, Omerta, HugoDécrypte… |
| `createur` | 20 | 19 | 5 013 | Clément Viktorovitch, Thaïs d'Escufon, Juan Branco, Tatiana Ventôse, Idriss Aberkane, Les Incorrectibles… |
| `institution` | 1 | 1 | 696 | Élysée |

Origine des chaînes (`source_ajout`) : 17 viennent des listes de l'utilisateur, 59 de Wikidata et 69 de recherches faites par Claude dans l'API YouTube.

**Rattachement des personnalités** (`personne_id` → parti dans `int_personnes`) : 20 chaînes de personnalités LFI, 6 RN, 4 Ensemble, 3 PCF (rattachement financier AMO, qui compte aussi Ruffin et Autain), 2 chacun pour Horizons, Reconquête, LR et UDR, et 1 pour chacun des autres partis. Ce déséquilibre vient de la présence réelle sur YouTube, et de Wikidata, qui renseigne mieux les chaînes des députés LFI. On ne compare donc jamais des sommes par parti, seulement des moyennes par chaîne, et en le rappelant.

## Critères d'inclusion

1. **Personnalités** : **toute** chaîne officielle d'une personne de `int_personnes` (députés, sénateurs et ministres d'AMO20, plus la liste hors Parlement) que l'on trouve, rattachée par `personne_id`. Les chaînes sans vidéo depuis le 2024-06-09 restent dans le seed avec `statut_collecte = suspendu`. Deux sources : Wikidata (propriété P2397, chaîne YouTube, via `ingestion/influence/decouvrir_chaines.py`) et des recherches par nom dans l'API. Les noms cherchés ont été choisis pour couvrir tous les partis représentés à l'Assemblée ou ayant présenté une liste nationale. Cherchés sans chaîne active : Raphaël Glucksmann (chaîne sans vidéo publique, suspendue), Fabien Roussel (25 vidéos, statut officiel incertain), Philippe Poutou (aucune chaîne officielle), François Hollande, Ségolène Royal, Laurent Wauquiez, David Lisnard (chaînes abandonnées depuis 2007 à 2017). Pas encore cherchés : Olivier Faure, Boris Vallaud, Gérald Darmanin, Sébastien Lecornu, François Bayrou, entre autres.
2. **Partis** : chaîne nationale officielle et active, d'un parti représenté au Parlement ou ayant au moins 10 000 abonnés. Pas de chaîne nationale trouvée pour Reconquête (c'est la chaîne d'Éric Zemmour qui en tient lieu), Horizons et Debout la France. La chaîne « Union nationale » (coalition RN-Ciotti de juin 2024), rattachée à Reconquête par Wikidata, n'a rien publié depuis juin 2024 : écartée.
3. **Médias et créateurs** : chaîne francophone qui publie régulièrement sur l'actualité ou la vie politique française, de préférence avec au moins 50 000 abonnés. Les chaînes ajoutées par l'utilisateur sont gardées même en dessous (Franc-Tireur, Résonance Patriote 2). Les chaînes de médias et de créateurs ne portent aucune étiquette politique dans le seed (principe « mesurer, pas qualifier »).

La présence effective sur YouTube est très inégale d'un camp à l'autre : par exemple, sept personnalités LFI ou ex-LFI ont une chaîne active, contre aucune pour le PS ou Les Écologistes. Cela fait partie de ce qu'on mesure ; ce n'est pas un défaut de la sélection. Il faut quand même le rappeler à chaque comparaison.

## Critères d'exclusion

- **Chaînes de télévision** (BFMTV, CNews, Europe 1 TV, TPMP, Public Sénat, LCP, Brut) : elles relèvent de l'axe médias, et leur volume est hors de proportion (de 16 000 à 90 000 vidéos chacune). franceinfo, à la fois radio et télévision, est gardée avec les radios.
- **Radios musicales** (Skyrock, NRJ, Fun Radio, Europe 2, Oüi FM, France Musique) : peu de contenu politique. Radio Nova, ajoutée par l'utilisateur, est gardée pour ses chroniques.
- Chaînes de fans, de rediffusion et de compilation non officielles (nombreuses autour de Bardella, Zemmour et Asselineau).
- Chaînes sans vidéo depuis le 2024-06-09 : gardées dans le seed avec `statut_collecte = suspendu` (Usul).

## Biais connus

- **Production** : un créateur seul, un parti et une rédaction n'ont ni les mêmes moyens ni le même rythme (de 27 vidéos pour Les Républicains à 5 205 pour Frontières sur la même période). On ne compare jamais des nombres bruts de vidéos, seulement des parts.
- **Support** : formats très différents d'une chaîne à l'autre (durée médiane de 27 s à 2 h 20, de 0 à 98 % de formats courts). Beaucoup de chaînes de personnalités reprennent des extraits de leurs passages à la télévision : c'est leur parole, mais choisie par elles.
- **Collecte** : seules les métadonnées sont lues (titre, description). Ce qui est dit dans la vidéo n'est pas vu.
- **Mentions de soi** : les chaînes de personnalités se citent elles-mêmes (1 571 mentions dans les titres). La colonne `mention_de_soi` de `int_youtube__mentions` permet de les écarter. Deux cas voisins ne sont pas marqués : un parti qui cite son dirigeant (UPR et Asselineau) et l'Élysée qui cite le Président.
- **Symétrie** : la recherche des personnalités et des partis a suivi une liste écrite, couvrant tous les partis. Pour les médias et les créateurs, l'équilibre n'est pas mesuré : la liste couvre des chaînes qui se réclament de la gauche radicale à la droite nationaliste, plus des chaînes d'information générale, mais rien ne garantit que les audiences soient comparables d'un camp à l'autre.

## Décisions et historique

- 2026-12-03 : liste initiale de 10 chaînes (décision de l'utilisateur) ; période depuis le 2024-06-09 ; métadonnées seulement, API officielle seulement.
- 2026-12-03 : à la demande de l'utilisateur, ajout des radios d'information (les radios étaient jusque-là exclues avec les télévisions), de Raphaël Glucksmann et Marine Tondelier ; recherche systématique dans Wikidata (`decouvrir_chaines.py`) : 42 personnalités rattachées à `int_personnes`, Philippe de Villiers (ajouté à la liste hors Parlement), 9 partis. 11 chaînes de personnalités suspendues (aucune vidéo depuis le 2024-06-09). Collecte rendue incrémentale.
- 2026-12-03 : à la demande de l'utilisateur, ajout des chaînes de personnalités et de partis (exclues jusque-là), de 5 chaînes de sa nouvelle liste et de 66 chaînes trouvées par recherche (API YouTube, 53 requêtes). Ajout de `type_acteur`, `personne_id` et `mention_de_soi`. François Asselineau ajouté à `personnalites_hors_parlement.csv`.
