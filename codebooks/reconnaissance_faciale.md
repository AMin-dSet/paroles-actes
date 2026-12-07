# Codebook : reconnaissance faciale et vidéosurveillance algorithmique

| Champ | Valeur |
|---|---|
| Version | 0.1 |
| Date | 2026-12-05 |
| Module | évolution des positions ([fiche](../docs/methodologie/evolution_positions.md)) |
| Seeds | `positions_propositions.csv`, `positions_motifs.csv`, `positions_paroles.csv`, `positions_scrutins.csv` |
| Codage | assistant (Claude), **à relire par une personne** |

## 1. Pourquoi trois propositions et pas une

Le débat public dit « reconnaissance faciale » pour des dispositifs différents. Si l'on codait un seul « pour ou contre la reconnaissance faciale », on fabriquerait de faux revirements : on peut défendre la détection automatique de mouvements de foule et refuser l'identification des passants. C'est d'ailleurs l'argument central des défenseurs de la vidéosurveillance algorithmique (« il n'y aura pas de reconnaissance faciale »). On code donc séparément :

| `proposition_id` | Proposition : ce qu'on approuve quand on est « pour » |
|---|---|
| `rf_temps_reel` | Identifier des personnes par reconnaissance faciale **en temps réel**, sur la voie publique ou dans les lieux ouverts au public, par les forces de l'ordre |
| `rf_a_posteriori` | Utiliser la reconnaissance faciale **sur des images enregistrées**, pour identifier une personne après les faits (enquête, recherche d'un suspect) |
| `vsa_sans_identification` | Utiliser des **algorithmes sur les images de vidéoprotection sans identifier les personnes** : mouvements de foule, objets abandonnés, départs de feu, gestes de vol en magasin |

Quand un énoncé parle de « reconnaissance faciale » sans autre précision, on le code `rf_temps_reel` **seulement** si le contexte désigne la surveillance de l'espace public. Sinon, on code `ambigu` sur la proposition la plus proche, avec une note.

**Hors champ (non codé)** :
- l'authentification volontaire (déverrouiller un téléphone, passeport biométrique aux frontières) ;
- les fichiers biométriques sans traitement d'images de surveillance (empreintes, ADN) ;
- les algorithmes de renseignement sur les données de connexion ;
- les usages à l'étranger évoqués sans position sur la France.

## 2. Valeurs de `position`

| Valeur | Règle | Exemple type |
|---|---|---|
| `pour` | L'orateur approuve la proposition ou demande sa mise en œuvre | « Il faut autoriser la reconnaissance faciale pour retrouver les terroristes » |
| `contre` | L'orateur la refuse, demande son interdiction, ou la présente comme une ligne à ne pas franchir | « La reconnaissance faciale sera interdite » (dit comme une garantie) |
| `sous_conditions` | Approbation subordonnée à des conditions explicites (champ restreint, autre texte, contrôle d'un juge) | « Strictement limitée à la détection de l'abandon de bagages » |
| `ambigu` | Le sens ne se déduit pas de l'extrait, ou l'orateur rapporte la position d'autrui | « Certains proposent la reconnaissance faciale… » |
| `abstention` | **Votes seulement** : abstention sur un scrutin rattaché | |

Règles :
- **Une garantie vaut position.** Un ministre ou un rapporteur qui défend un texte en disant « il n'y aura pas de reconnaissance faciale » est codé `contre` sur `rf_temps_reel` à cette date. S'il défend le dispositif, il est aussi codé `pour` sur `vsa_sans_identification`. Une simple description (« le dispositif ne recourt pas à… ») n'est codée que si elle est présentée comme une garantie.
- **On code l'énoncé, pas l'intention supposée.** Aucune inférence à partir du parti ou de la fonction.
- **La citation est exacte et courte** (une ou deux phrases), copiée de la source. Les espaces insécables de la typographie française sont saisis comme des espaces ordinaires ; le test les normalise.
- **La fonction n'est pas saisie.** Le modèle la calcule : titre gouvernemental d'après vie-publique.fr pour un membre du gouvernement, siège et groupe du jour pour un député.

## 3. Votes

Un scrutin est rattaché à une proposition dans `positions_scrutins.csv`, avec la position que donne chaque sens de vote :

| Cas | `position_si_pour` | `position_si_contre` |
|---|---|---|
| Article ou amendement qui instaure le dispositif | `pour` | `contre` |
| Amendement de suppression de cet article | `contre` | `pour` |
| Amendement qui ne fait que rappeler une interdiction | `contre` | *(vide)* |

Dans le dernier cas, voter contre ne dit rien : le député peut juger l'interdiction déjà acquise (avis « satisfait »). On ne fabrique donc pas de position « pour ».

On ne rattache un scrutin que si son objet correspond au périmètre de la proposition. Les sources servent à le vérifier : le titre du scrutin, le compte rendu de la présentation de l'amendement. Les votes sur l'ensemble d'un texte ne sont pas rattachés, parce qu'un texte contient bien d'autres mesures.

## 4. Cas limites relevés pendant le codage (v0.1)

- **Objection au véhicule, pas au fond.** Julien Rancoule (RN, 2 février 2026) critique l'usage des lois JO « pour faire passer la VSA » et ajoute : « Nous pourrons alors éventuellement le voter pour tester concrètement un tel dispositif. » Ce passage est codé `sous_conditions`. Jordan Guitton (RN, 22 mars 2023) dit « Cette expérimentation est une très bonne chose et nous voterons l'article 7 » tout en reprochant le même détour par les JO : codé `pour`, avec une note.
- **Changement de périmètre.** Éric Martineau (MoDem) n'est « pas personnellement opposé » à la VSA, mais refuse la voie choisie pour les commerces (février 2026) : `sous_conditions`. Il soutient la VSA pour les grands événements (juillet 2026) : `pour`. La proposition `vsa_sans_identification` couvre les deux usages. Le changement détecté vient donc d'un changement d'usage autant que d'opinion : c'est à écrire dans la lecture.
- **Votes contradictoires dans un même débat.** Plusieurs députés votent contre la suppression de l'article 35 (JO 2030) puis contre l'article lui-même, dont certains par délégation. Ces paires sont signalées (`meme_sequence`, `par_delegation`) et ne sont pas lues comme des changements d'avis.
- **Écart entre ce qui est dit et ce qui est voté.** En février 2026, le RN se dit opposé à l'article 35 de la loi JO 2030, mais 22 députés RN votent pour en séance le 17 décembre 2025. L'écart vient peut-être d'un autre stade de la procédure (commission, commission mixte paritaire), absent de nos données : **cas à vérifier** avant toute lecture.
- **Rappel des motifs.** Un passage codé (Sacha Houlié, 22 mars 2023 : « Le traitement algorithmique prévu vise… ») n'est pas détecté : le paragraphe ne mentionne ni vidéo, ni image, ni caméra.
