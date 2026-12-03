# Description de corpus : chaînes YouTube

| Champ | Valeur |
|---|---|
| Question visée | Qui parle de qui sur YouTube, hors des médias traditionnels ? Que disent les personnalités et les partis sur leurs propres chaînes, et quels relais (médias en ligne, créateurs) font circuler quels noms et quels thèmes ? |
| Sources | API YouTube Data v3, voir [docs/sources.md](../../sources.md#influence--chaînes-youtube) |
| Période | du 2024-06-09 (dissolution) à la date de collecte |
| Date de collecte | 2026-12-03 (deux passages : 10 chaînes, puis 71) |
| Version des données | `data/raw/influence/youtube/2026-12-03/` |
| Volume | 81 chaînes (80 collectées), 57 556 vidéos |

## Composition (2026-12-03)

| Type (`type_acteur`) | Chaînes | Vidéos | Exemples |
|---|---|---|---|
| `personnalite` | 20 | 9 230 | Macron, Attal, Philippe, Retailleau, Le Pen, Bardella, Zemmour, Knafo, Maréchal, Philippot, Dupont-Aignan, Asselineau, Mélenchon, Panot, Bompard, Léaument, Boyard, Ruffin, Autain, Arthaud |
| `parti` | 12 | 4 680 | LFI, RN, LR, PS, Les Écologistes, Renaissance, PCF, LO, NPA, Les Patriotes, UPR, Place publique |
| `institution` | 1 | 696 | Élysée |
| `media` | 28 | 37 937 | Frontières, Franc-Tireur, Le Média, Blast, Mediapart, VA Plus, Boulevard Voltaire, Omerta, HugoDécrypte, Thinkerview… |
| `createur` | 19 (18 collectés) | 5 013 | Clément Viktorovitch, Thaïs d'Escufon, Juan Branco, Tatiana Ventôse, Idriss Aberkane, Les Incorrectibles, Gaspard G… |

Le seed garde la source de chaque ajout (`source_ajout`) : 15 chaînes viennent des listes de l'utilisateur, 66 de recherches faites par Claude.

## Critères d'inclusion

1. **Personnalités** : chaîne officielle et active (au moins une vidéo depuis le 2024-06-09) d'un responsable présent dans `int_personnes` (rattachée par `personne_id`, donc à son parti). Les noms cherchés ont été choisis pour couvrir tous les partis représentés à l'Assemblée ou ayant présenté une liste nationale. Cherchés sans chaîne retenue : Raphaël Glucksmann (chaîne sans vidéo), Marine Tondelier (2 vidéos), Fabien Roussel (25 vidéos, statut officiel incertain), Philippe Poutou (aucune chaîne officielle), François Hollande, Ségolène Royal, Laurent Wauquiez, David Lisnard (chaînes abandonnées depuis 2007 à 2017). Pas encore cherchés : Olivier Faure, Boris Vallaud, Gérald Darmanin, Sébastien Lecornu, François Bayrou, entre autres.
2. **Partis** : chaîne nationale officielle et active. Pas de chaîne nationale trouvée pour Reconquête (c'est la chaîne d'Éric Zemmour qui en tient lieu), Horizons et Debout la France.
3. **Médias et créateurs** : chaîne francophone qui publie régulièrement sur l'actualité ou la vie politique française, de préférence avec au moins 50 000 abonnés. Les chaînes ajoutées par l'utilisateur sont gardées même en dessous (Franc-Tireur, Résonance Patriote 2). Les chaînes de médias et de créateurs ne portent aucune étiquette politique dans le seed (principe « mesurer, pas qualifier »).

La présence effective sur YouTube est très inégale d'un camp à l'autre : par exemple, sept personnalités LFI ou ex-LFI ont une chaîne active, contre aucune pour le PS ou Les Écologistes. Cela fait partie de ce qu'on mesure ; ce n'est pas un défaut de la sélection. Il faut quand même le rappeler à chaque comparaison.

## Critères d'exclusion

- **Chaînes de télévision et grandes radios** (BFMTV, CNews, franceinfo, Europe 1, Sud Radio, TPMP, Public Sénat, LCP, Brut). Elles relèvent de l'axe médias, et leur volume est hors de proportion : de 16 000 à 183 000 vidéos chacune, ce qui pèserait sur le quota et noierait les autres chaînes. **Incohérence à trancher** : Radio Nova (ajoutée par l'utilisateur) et Ligne Droite (matinale de Radio Courtoisie) sont des radios et sont gardées.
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
- 2026-12-03 : à la demande de l'utilisateur, ajout des chaînes de personnalités et de partis (exclues jusque-là), de 5 chaînes de sa nouvelle liste et de 66 chaînes trouvées par recherche (API YouTube, 53 requêtes). Ajout de `type_acteur`, `personne_id` et `mention_de_soi`. François Asselineau ajouté à `personnalites_hors_parlement.csv`.
