# Fiche : un élu à la fois

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.1 |
| Modèles dbt | `mart_elus`, `mart_elus_fonctions`, `mart_elus_votes`, `mart_elus_textes`, `mart_elus_propositions`, `mart_elus_themes_mois`, `mart_elus_prises_de_position` (avec `int_elus*`) |
| Page | onglet « Élus » du site (`site/elus.html`, données : `analysis/construire_elus.py`) |
| Dernière mise à jour | 2026-12-27 |

## 1. Question

Pour un député : qu'a-t-il dit, voté et proposé depuis juin 2022, sur quels thèmes, et quand ?

La page ne répond pas à « est-il cohérent ? » ni à « que pense-t-il ? ». Elle rassemble des faits datés et leurs sources.

## 2. Quels élus

Les 842 personnes qui ont siégé à l'Assemblée pendant les 16e et 17e législatures, dont 574 en fonction au 27 décembre 2026. Le Sénat n'est pas couvert.

**Périodes de siège.** L'Assemblée date souvent du jour des élections générales le mandat d'un suppléant, d'un élu de législative partielle ou d'un ministre revenu siéger. La page aurait alors compté comme « n'a pas voté » des scrutins tenus avant leur arrivée. La vraie date d'arrivée est celle de l'entrée dans un groupe, non-inscrits compris (`int_elus__sieges`). Contrôle : à chacun des scrutins, 572 à 577 députés sont comptés comme siégeant, et aucun vote enregistré ne tombe hors de ces périodes (test `assert_elus_effectif_a_chaque_scrutin`).

**Gouvernement.** Un ministre ne vote pas et parle au nom du Gouvernement. Ses prises de parole sont montrées, signalées, et laissées hors des comparaisons avec les autres députés.

## 3. Votes

Scrutins publics sur l'ensemble d'un texte (597), motions de censure (71), votes de confiance ou sur une déclaration du Gouvernement (5). Les votes sur les amendements et les articles sont écartés : leur intitulé ne dit pas ce qu'ils changent.

- **Dernier vote de chaque texte.** Un texte est voté plusieurs fois (première lecture, commission mixte paritaire…). La fresque montre tous les votes ; le résumé garde, pour chaque texte, le dernier auquel l'élu a pris part.
- **N'a pas voté.** Ce n'est pas une position : réunion de commission, circonscription, congé, présidence de séance… Les données n'en donnent pas la raison. La participation est toujours affichée avec celle de l'ensemble des députés aux mêmes scrutins, qui est basse (39 % depuis 2022).
- **Motions de censure.** L'Assemblée n'enregistre que les votes pour. « Pas votée » ne permet pas de distinguer un refus d'une absence.
- **Différent de son groupe.** L'élu a pris part au vote autrement que la majorité des votants de son groupe ce jour-là (3 votants au moins, jamais pour les non-inscrits). Pour une motion de censure : il l'a votée alors que la majorité des membres de son groupe ne l'a pas fait. Une simple absence n'est jamais comptée comme un écart.

## 4. Propositions

Propositions de loi et de résolution déposées par des députés (`raw_an_propositions`), avec leurs premiers signataires et cosignataires. Les signatures retirées ne sont pas comptées. Le sort du texte est déduit des étapes de son dossier : devenu loi, adopté, rejeté, retiré, débattu, examiné en commission, ou seulement déposé.

Cosigner est un acte léger, souvent collectif : la moitié des élus en ont cosigné plus de 140. La page met donc en avant les textes portés en premier signataire. Les amendements ne sont pas repris.

## 5. Prises de position

Phrases dites en séance publique qui contiennent à la fois un mot du thème et une formule explicite (`dbt/seeds/prises_de_position_motifs.csv`) :

| Type | Exemples | Phrases |
|---|---|---|
| Annonce de vote | « nous voterons contre », « je m'abstiendrai » | 834 |
| Soutien | « je suis favorable à », « nous défendons » | 1 706 |
| Opposition | « nous refusons », « je suis contre » | 1 019 |
| Demande ou proposition | « nous proposons », « je souhaite que » | 5 380 |
| « Il faut » | « il faut », « nous devons » | 7 739 |

Les phrases interrogatives, conditionnelles (« si nous voulions… ») ou qui rapportent les mots d'un autre sont écartées autant que possible. La phrase est citée mot pour mot et renvoie au compte rendu (test `assert_elus_prises_de_position_exactes`).

**Précision mesurée.** 120 phrases tirées au hasard (24 par type), relues le 2026-12-27 par l'assistant qui a écrit les motifs, une seule fois : une relecture indépendante reste à faire.

| Type | Phrases justes |
|---|---|
| Annonce de vote | 22 sur 24 |
| Soutien | 22 sur 24 |
| Opposition | 22 sur 24 |
| Demande ou proposition | 19 sur 24 |
| « Il faut » | 21 sur 24 |
| **Ensemble** | **106 sur 120 (88 %)** |

Erreurs rencontrées : accord sur un point de procédure (« je suis d'accord avec vous »), propos prêtés à un adversaire, mot du thème pris dans un autre sens. Après cette mesure, un seul mot a été ajouté aux exclusions (« tout de même rappeler »).

**Rappel non mesuré.** L'absence de phrase ne veut pas dire absence de position : elle peut être dite autrement, en commission, dans la presse ou sur les réseaux. Quand un thème n'a aucune phrase explicite, la page montre les deux derniers extraits où l'élu en parle.

## 6. Thèmes

Les thèmes sont ceux du site (`themes.csv`). Pour une prise de parole : les motifs habituels, sur le paragraphe entier. Pour un scrutin ou une proposition, le titre seul est connu ; des mots trop courants dans un discours mais clairs dans un titre (« santé », « eau ») s'ajoutent aux motifs (`themes_titres.csv`).

| Textes | Rattachés à un thème au moins |
|---|---|
| Scrutins sur l'ensemble d'un texte | 395 sur 597 (66 %) |
| Propositions de députés | 2 275 sur 3 984 (57 %) |

Les autres portent surtout sur des sujets que le site ne suit pas (défense, sport, culture, transports, conventions internationales) : ils n'apparaissent que sous « Tous les thèmes ». Sur 80 rattachements tirés au hasard et relus le 2026-12-27, 74 étaient justes (92 %). Les erreurs viennent d'un mot pris dans un autre sens : « dissuasion nucléaire » rattachée à l'énergie, « pluralisme ethnique » aux médias.

## 7. Résumé par thème

Il est produit par des règles, sans intelligence artificielle : la même suite de décomptes et de titres pour tous les élus.

- **Part du thème** : part des prises de parole de l'élu qui mentionnent le thème, comparée à celle de tous les députés pendant les mêmes mois. Affichée à partir de 50 prises de parole hors Gouvernement.
- **Votes** : dernier vote sur chaque texte ; les textes cités d'abord sont ceux de la chronologie du site, puis ceux qui ont réuni le plus de votants.
- **Citation** : la phrase la plus récente parmi les annonces de vote, soutiens et oppositions ; à défaut, une demande, puis un « il faut ». Elle n'est pas choisie pour son caractère représentatif.

## 8. Comment ces chiffres pourraient être mal repris

- « Untel n'a voté que 23 % des textes » : la moyenne est de 39 %, et les présidents de groupe, membres du bureau ou élus d'outre-mer votent moins sans être inactifs.
- « Untel n'a rien dit sur tel sujet » : la page ne lit que la séance publique.
- « Untel a soutenu telle proposition » parce qu'il l'a cosignée avec tout son groupe.
- Une phrase isolée partagée sans son contexte. Le lien vers le compte rendu est toujours donné.

Il n'y a volontairement ni classement, ni score, ni comparaison d'élus deux à deux sur cette page.

## 9. Limites connues

- Interventions en commission, questions écrites et amendements non repris.
- Un texte de même titre redéposé dans une autre législature est traité comme le même texte.
- Les fonctions gouvernementales viennent des mandats publiés par l'Assemblée, qui commencent parfois quelques jours après la nomination.
- Les événements de la chronologie sont une sélection de l'équipe du projet (`evenements.csv`), avec leurs sources.
