# Description de corpus : chaînes YouTube

| Champ | Valeur |
|---|---|
| Question visée | Qui parle de qui, et comment, hors des médias traditionnels ? Quelles personnalités et quels thèmes circulent sur des chaînes qui font l'opinion, en particulier auprès d'un public jeune ? |
| Sources | API YouTube Data v3, voir [docs/sources.md](../../sources.md#influence--chaînes-youtube) |
| Période | du 2024-06-09 (dissolution) à la date de collecte |
| Date de collecte | première collecte le 2026-12-03 |
| Version des données | `data/raw/influence/youtube/2026-12-03/` |
| Volume | 10 chaînes, 8 838 vidéos (de 42 pour PRAXIS à 4 192 pour Radio Nova) |

## Critères d'inclusion

**Aucun critère écrit pour l'instant.** La liste initiale (2026-12-03) a été fournie par une seule personne : Le Fil d'Actu, URBANIA FR, Clément Viktorovitch, Canard Réfractaire, QG TV, Le Dessous des Cartes (ARTE), Radio Nova, Ami des lobbies, Le Monde Moderne, PRAXIS. Elle mélange des chaînes de médias établis (ARTE, Radio Nova, URBANIA) et des chaînes de créateurs ou de médias indépendants. Ces deux types d'acteurs sont à distinguer dans les analyses.

Critère proposé, à valider avant toute comparaison entre chaînes :

1. chaîne francophone qui publie régulièrement sur l'actualité ou la vie politique française (au moins une vidéo par mois sur la période) ;
2. audience minimale (par exemple 50 000 abonnés) ;
3. tous les bords : pour chaque chaîne ajoutée, chercher des chaînes d'audience comparable sur les autres bords, et noter dans le seed (`source_ajout`) d'où vient chaque chaîne.

## Critères d'exclusion

- Comptes personnels d'élus et de partis : ce sont des acteurs, pas des relais ; ils relèvent d'un autre corpus (prises de parole des personnalités).
- Chaînes de chaînes de télévision ou de journaux déjà couverts par l'axe presse, sauf décision contraire notée ici.

## Biais connus

- **Production** : un créateur seul et une rédaction n'ont ni les mêmes moyens ni le même rythme (de 42 à 4 192 vidéos sur la même période). On ne compare donc jamais des nombres bruts de vidéos, mais des parts (vidéos qui citent une personne / vidéos de la chaîne).
- **Support** : formats très différents d'une chaîne à l'autre (durée médiane de 72 s à 24 min, 25 à 85 % de formats courts). Les titres de formats courts sont souvent faits de mots-dièse (`#macron`).
- **Collecte** : seules les métadonnées sont lues (titre, description). Ce qui est dit dans la vidéo n'est pas vu : une vidéo peut parler d'une personnalité sans la nommer dans son titre.
- **Symétrie** : **non vérifiée, et probablement pas atteinte**. La liste n'a pas été construite pour couvrir tous les bords et ne contient aucune chaîne qui se réclame de la droite ou de l'extrême droite. En l'état, le corpus ne permet aucune comparaison entre bords politiques ; il sert à mettre au point la collecte et les mesures.

## Décisions et historique

- 2026-12-03 : liste initiale de 10 chaînes (décision de l'utilisateur) ; période depuis le 2024-06-09 ; métadonnées seulement, API officielle seulement.
