"""Data of the "Partis" tab of the website: a list, and one file per party.

Called by construire_site.py after construire_elus.py, whose files it completes: the votes,
the texts, the events and the deputies are those of donnees/elus/. Everything comes from the
dbt marts (mart_partis_*); the page (site/partis.js) only filters by theme and period, counts
and draws. Rows are short arrays, in the order given in the comments:

  donnees/partis/index.js   parties, from left to right
  donnees/partis/<id>.js    one party: votes, texts, speeches by speaker, sentences

A vote, a text or a deputy is designated by its rank in donnees/elus/, a theme by its rank
and a month by its number, as there. See docs/methodologie/partis.md.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

import duckdb
from construire_elus import Rangs, rang_mois
from construire_lois import par_cle

# "s": a motion of censure that most of the group did not vote for
POSITIONS = {"pour": "p", "contre": "c", "abstention": "a", "pas_pour": "s"}

# scrutin_uid, position, enough voters, divided, for, against, abstentions, members
Vote = tuple[str, str | None, bool, bool, int, int, int, int]


def votes_du_parti(
    votes: Sequence[Vote], rangs: dict[str, int]
) -> tuple[str, list[list[int] | int], list[int]]:
    """Votes of a party in the order of the list: one letter per vote ("x": as many voters on
    both sides, "-": too few voters, ".": no group that day), the counts (0 when there is
    none) and the ranks of the votes where its members were divided."""
    lettres, decomptes, partages = ["."] * len(rangs), [0] * len(rangs), []
    for uid, position, assez, partage, *compte in votes:
        i = rangs[uid]
        lettres[i] = POSITIONS[position] if position else ("x" if assez else "-")
        decomptes[i] = compte
        if partage:
            partages.append(i)
    return "".join(lettres), decomptes, sorted(partages)


def construire_partis(
    con: duckdb.DuckDBPyConnection,
    dossier: Path,
    ecrire: Callable[[Path, str, object], int],
    rangs: Rangs,
) -> tuple[int, int]:
    """Write donnees/partis/*.js; gives the number of parties and the bytes written."""

    def q(sql: str) -> list[tuple]:
        return con.execute(sql).fetchall()

    partis = q(
        """select parti_id, nom, famille, n_deputes, n_deputes_depuis_2022, president_id
           from mart_partis order by ordre"""
    )
    groupes = par_cle(
        q(
            """select parti_id, groupe, groupe_nom, date_debut, date_fin, groupe_ref
               from mart_partis_groupes order by parti_id, date_debut"""
        )
    )
    taille = ecrire(
        dossier / "index.js",
        "partis",
        {
            # party, name, family (key of its logo), deputies today, since 2022, who chairs
            # the group (rank), groups: short name, name, first day, last day, reference
            "partis": [[*p[:5], rangs.elus[p[5]], groupes[p[0]]] for p in partis]
        },
    )

    declares = par_cle(
        q(
            """select parti_id, parti_declare, n_deputes, date_declaration
               from mart_partis_rattachements order by parti_id, n_deputes desc, parti_declare"""
        )
    )
    votes = par_cle(
        q(
            """select parti_id, scrutin_uid, position, assez_de_votants, partage,
                      n_pour, n_contre, n_abstention, nb_membres
               from mart_partis_votes"""
        )
    )
    propositions = par_cle(
        q(
            """select parti_id, dossier_uid, collectif, auteur_id, n_auteurs, n_signataires,
                      effectif
               from mart_partis_propositions"""
        )
    )
    passages = par_cle(
        q(
            """select parti_id, theme_id, mois, personne_id, n_passages
               from mart_partis_orateurs_mois order by all"""
        )
    )
    phrases = par_cle(
        q(
            """select parti_id, jour, document_id, type_position, phrase, personne_id,
                      au_nom_du_groupe, list(theme_id order by theme_id)
               from mart_partis_prises_de_position
               group by parti_id, jour, document_id, rang, type_position, phrase, personne_id,
                        au_nom_du_groupe
               order by parti_id, jour desc, document_id, rang"""
        )
    )
    for parti in partis:
        ref = parti[0]
        lettres, decomptes, partages = votes_du_parti(votes[ref], rangs.scrutins)
        taille += ecrire(
            dossier / f"{ref}.js",
            "parti",
            {
                "id": ref,
                # as for a deputy: kind, short name, full name, first day, last day
                "fonctions": [["groupe", *g[:4]] for g in groupes[ref]],
                # party declared by the deputies of the group, number, date
                "declares": declares[ref],
                "votes": lettres,
                "decomptes": decomptes,
                "partages": partages,
                # text, signed by half of the group, first signatory, how many of them,
                # signatories in the group, members that day
                "signatures": sorted(
                    [rangs.textes[uid], int(collectif), rangs.elus.get(auteur), *compte]
                    for uid, collectif, auteur, *compte in propositions[ref]
                ),
                # theme (-1: all), month, speaker, number
                "passages": [
                    [rangs.themes.get(t, -1), rang_mois(mois), rangs.elus[qui], n]
                    for t, mois, qui, n in passages[ref]
                ],
                # day, paragraph, kind of wording, sentence, speaker, for the group, themes
                "phrases": [
                    [jour, doc, type_, phrase, rangs.elus[qui], int(nom),
                     [rangs.themes[t] for t in th]]
                    for jour, doc, type_, phrase, qui, nom, th in phrases[ref]
                ],
            },
        )  # fmt: skip
    return len(partis), taille
