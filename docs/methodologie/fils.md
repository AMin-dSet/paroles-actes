# Fiche : suivre un sujet de loi en loi

| Champ | Valeur |
|---|---|
| Statut | **expérimental** |
| Version | 0.1 |
| Tables | `dbt/seeds/fils.csv`, `fils_etapes.csv`, `fils_changements.csv`, `fils_mots.csv` ; modèle `mart_fils_etapes` |
| Page | « Et ensuite ? » et « Et avant ? » sous les événements d'un thème ; « Sur le même sujet » sur la page d'une loi (`site/fil.js`, données : `analysis/construire_fils.py`) |
| Dernière mise à jour | 2027-01-02 |

## 1. Question

Que devient un texte ou un événement une fois passé ? Et quand plusieurs lois touchent aux mêmes règles, qu'est-ce qui a changé au total, entre la situation de départ et aujourd'hui ?

Un **fil** répond pour un sujet précis. Il y en a un pour l'instant : le stockage de l'eau pour l'agriculture, de la loi sur l'eau de 1992 à décembre 2026.

## 2. Qui écrit les textes

**Une intelligence artificielle (Claude) rédige les résumés et le tableau**, à partir des pages citées. C'est la seule partie du site dans ce cas. Chaque bloc affiché le dit, avec la date de rédaction, et dit si une personne a relu les textes. La colonne `statut` de `fils.csv` vaut « à relire » jusqu'à cette relecture, puis « relu ».

Ce qui ne vient pas de l'IA : le nombre de voix, lu dans les données de l'Assemblée à partir du numéro du scrutin, et le classement des étapes, fait par leur date.

## 3. Contenu d'un fil

- **Étapes** (`fils_etapes`) : une date, une nature (loi, décret, justice, Assemblée, Gouvernement, préfecture, manifestation), un titre, un résumé court, une ou deux sources. Une loi est placée à la date de la loi ; le vote de l'Assemblée garde sa propre date.
- **Changements** (`fils_changements`) : une ligne par règle. « Avant » décrit la règle à une date fixe, écrite dans `fils.csv` (`avant_date`) : novembre 2023 pour l'eau, quand le moratoire a été débattu. « Aujourd'hui » décrit la règle à la date de rédaction. Viennent ensuite le texte qui l'a changée, son article, et la limite à connaître (réserve du Conseil constitutionnel, décret attendu, cas exclu). Une règle restée la même est gardée dans le tableau.
- **Mots** (`fils_mots`) : les termes techniques, en une phrase.

Sous un événement, « Et ensuite ? » commence par l'événement lui-même, avec son issue.

## 4. Règles de rédaction

1. Chaque phrase s'appuie sur une page lue et citée. Ordre de préférence : texte de loi ou décision de justice, rapport parlementaire, communiqué officiel, presse.
2. Un fait que les sources ne disent pas est écrit comme tel (« aucune source lue ne relie cette décision à la loi d'urgence »).
3. Pas de mot favorable ou défavorable. « Mégabassine », mot des opposants, est employé pour le moratoire, dont c'est le titre ; ailleurs, le site écrit « réserve », « retenue » ou « stockage de l'eau ».
4. Les décisions de justice sont citées dans les deux sens : annulations, suspensions, validations.

Des tests dbt refusent une loi, un événement ou un scrutin absents des données, une loi placée à une autre date que la sienne, et un texte sans source.

## 5. Limites

- **Le choix des étapes et des règles est discutable.** Il est fait par l'IA, puis soumis à la relecture. Une décision locale peut manquer.
- **Une règle écrite n'est pas un effet mesuré.** Le tableau dit ce que les textes permettent ou interdisent, pas le nombre de réserves construites.
- **Textes des lois** : lus dans la version adoptée publiée par le Sénat, avec la décision du Conseil constitutionnel. Les articles censurés ne sont pas repris.
- **Presse professionnelle** : certaines décisions de justice ne sont connues que par elle (Réussir, Actu-Environnement).
- **Le fil ne se met pas à jour seul.** Il vaut à la date affichée.
- **Chaque loi touche à d'autres sujets**, comme les pesticides ou les élevages, qui ne sont pas suivis ici.

## 6. Ajouter un fil

Écrire les quatre tables, lancer `make build` puis `make site`. Pour qu'un événement ouvre le fil, mettre son `evenement_id` sur l'étape correspondante (un événement n'ouvre qu'un seul fil). Pour qu'une loi affiche le tableau, mettre son numéro dans `loi_numero`.

## 7. Historique

| Version | Date | Changement |
|---|---|---|
| 0.1 | 2027-01-02 | Premier fil : stocker l'eau pour l'agriculture, 18 étapes, 13 règles. |
