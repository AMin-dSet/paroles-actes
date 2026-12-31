"""Data of the "Élus" tab of the website: a list, what all deputies share, one file each.

Called by construire_site.py. Everything comes from the dbt marts (mart_elus_*); the page
(site/elus.js) only filters by theme and period, counts and draws. Rows are written as short
arrays, in the order given in the comments, to keep the files light:

  donnees/elus/index.js    themes, groups, deputies (list and search)
  donnees/elus/commun.js   votes, texts, events, speeches of all deputies together
  donnees/elus/<PA...>.js  one deputy: votes, signatures, speeches, sentences

A vote or a text is designated by its rank in commun.js, a theme by its rank in index.js, a
month by the number of months since MOIS_0. See docs/methodologie/elus.md.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import NamedTuple

import duckdb
from construire_lois import par_cle
from graph_positions import reference_url

MOIS_0 = date(2022, 6, 1)  # the 16th legislature begins on 2022-06-28
N_EXTRAITS = 2  # quotes shown for a theme without any explicit statement
MIN_MOTS_EXTRAIT = 25

# one letter per vote; "-": sitting but took no part; ".": not a deputy that day
POSITIONS = {"pour": "p", "contre": "c", "abstention": "a", "non_votant": "n", None: "-"}
# majority of the group; "s": most of the group did not vote for the motion of censure
POSITIONS_GROUPE = {"pour": "p", "contre": "c", "abstention": "a", "pas_pour": "s", None: "-"}


class Rangs(NamedTuple):
    """Rank of each deputy, vote, text and theme in the files written here: the other pages
    designate them in the same way."""

    elus: dict[str, int]
    scrutins: dict[str, int]
    textes: dict[str, int]
    themes: dict[str, int]


def rang_mois(jour: date) -> int:
    return (jour.year - MOIS_0.year) * 12 + jour.month - MOIS_0.month


def chaine_votes(
    votes: Sequence[tuple[str, str | None, str | None]], rangs: dict[str, int]
) -> tuple[str, str]:
    """Votes of a deputy (vote, position, position of the group) as two strings with one
    letter per vote of the list, in its order."""
    siens, groupe = ["."] * len(rangs), ["."] * len(rangs)
    for uid, position, position_groupe in votes:
        siens[rangs[uid]] = POSITIONS[position]
        groupe[rangs[uid]] = POSITIONS_GROUPE[position_groupe]
    return "".join(siens), "".join(groupe)


def construire_elus(
    con: duckdb.DuckDBPyConnection,
    dossier: Path,
    ecrire: Callable[[Path, str, object], int],
    extrait: Callable[[str, re.Pattern], list[str] | None],
) -> tuple[Rangs, int]:
    """Write donnees/elus/*.js; gives the ranks used in them and the bytes written."""

    def q(sql: str) -> list[tuple]:
        return con.execute(sql).fetchall()

    themes = q("select theme_id, libelle, motif from themes order by libelle")
    rang_theme = {t[0]: i for i, t in enumerate(themes)}
    motifs = [re.compile(t[2]) for t in themes]
    themes_textes: dict[tuple[str, str], list[int]] = defaultdict(list)
    for type_, id_, theme in q(
        "select type_texte, texte_id, theme_id from int_elus__textes_themes order by all"
    ):
        themes_textes[type_, id_].append(rang_theme[theme])

    elus = q(
        """select personne_id, civilite, prenom, nom, groupe, departement, num_departement,
                  num_circo, en_fonction, legislature, premier_jour, dernier_jour, groupe_nom,
                  groupe_qualite, commission, coalesce(ordre_groupe, 999)
           from mart_elus order by strip_accents(lower(nom)), prenom"""
    )
    taille = ecrire(
        dossier / "index.js",
        "elus",
        {
            "genere": date.today(),
            "mois0": MOIS_0,
            "dernier_vote": q("select max(date_scrutin) from int_elus__scrutins")[0][0],
            "derniere_seance": q("select max(jour) from mart_elus_prises_de_position")[0][0],
            "themes": [t[:2] for t in themes],
            # first and last day of each legislature
            "legislatures": {
                leg: [debut, fin]
                for leg, debut, fin in q(
                    """select cast(legislature as integer), min(date_debut),
                              if(bool_or(date_fin is null), null, max(date_fin))
                       from int_elus__sieges group by 1 order by 1"""
                )
            },
            # group: name, place from left to right
            "groupes": {e[4]: [e[12], e[15]] for e in sorted(elus, key=lambda e: e[9])},
            # person, first name, name, group, department, its number, constituency,
            # sitting, last legislature
            "elus": [[e[0], e[2], e[3], e[4], e[5], e[6], e[7], int(e[8]), e[9]] for e in elus],
        },
    )

    # ---------- shared by all ----------
    scrutins = q(
        """select scrutin_uid, numero, legislature, date_scrutin, type_scrutin, objet, lecture,
                  resultat, nb_pour, nb_contre, nb_abstentions, loi_numero,
                  dense_rank() over (order by cle_texte)
           from int_elus__scrutins order by date_scrutin, numero"""
    )
    rang_scrutin = {x[0]: i for i, x in enumerate(scrutins)}
    textes = q(
        """select dossier_uid, type_proposition, titre, date_depot, statut, n_signataires, url,
                  loi_numero
           from mart_elus_textes order by date_depot, dossier_uid"""
    )
    rang_texte = {x[0]: i for i, x in enumerate(textes)}
    ensemble: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for mois, theme, n in q(
        """select mois, theme_id, sum(n_passages)::integer from mart_elus_themes_mois
           where not au_gouvernement group by all order by all"""
    ):
        ensemble[rang_theme.get(theme, -1)][rang_mois(mois)] = n
    taille += ecrire(
        dossier / "commun.js",
        "elusCommun",
        {
            # number, legislature, date, type, subject, reading, adopted, for, against,
            # abstentions, law, text voted on (same number for all its readings), themes
            "scrutins": [
                [*x[1:7], int("adopt" in (x[7] or "")), *x[8:], themes_textes["scrutin", x[0]]]
                for x in scrutins
            ],
            # type, title, date, outcome, signatories, address, law, themes
            "textes": [[*x[1:], themes_textes["dossier", x[0]]] for x in textes],
            # name, first day, last day if another, themes, address, vote if it is one
            "evenements": [
                [nom, debut, fin if fin != debut else None,
                 [rang_theme[t] for t in (th or "").split("|") if t in rang_theme],
                 reference_url(lien_type, lien_ref),
                 rang_scrutin.get(lien_ref)]
                for nom, debut, fin, th, lien_type, lien_ref in q(
                    f"""select libelle, date_debut, date_fin, themes, lien_type, lien_ref
                        from int_evenements where date_debut >= date '{MOIS_0}'
                        order by date_debut, evenement_id"""
                )
            ],
            # speeches of all deputies: theme (-1: all of them) -> month -> number
            "ensemble": ensemble,
            "formules": q(
                """select type_position, libelle from prises_de_position_motifs
                   order by priorite, type_position"""
            ),
        },
    )  # fmt: skip

    # ---------- one deputy ----------
    fonctions = par_cle(
        q(
            """select personne_id, type_fonction, intitule, intitule_long, date_debut, date_fin
               from mart_elus_fonctions order by personne_id, date_debut, type_fonction"""
        )
    )
    votes = par_cle(
        q("select personne_id, scrutin_uid, position, position_groupe from mart_elus_votes")
    )
    signatures = par_cle(
        q("select personne_id, dossier_uid, role from mart_elus_propositions order by 1, 2")
    )
    passages = par_cle(
        q(
            """select personne_id, theme_id, mois, au_gouvernement, n_passages
               from mart_elus_themes_mois order by all"""
        )
    )
    phrases = par_cle(
        q(
            """select personne_id, jour, document_id, type_position, phrase,
                      au_gouvernement, list(theme_id order by theme_id)
               from mart_elus_prises_de_position
               group by personne_id, jour, document_id, rang, type_position, phrase,
                        au_gouvernement
               order by personne_id, jour desc, document_id, rang"""
        )
    )
    # latest speeches on the themes where no explicit statement was found
    extraits = par_cle(
        q(
            f"""select d.acteur_id, d.theme_id, d.jour, d.document_id, i.texte
                from int_acteurs__documents_themes as d
                inner join mart_elus as e on d.acteur_id = e.personne_id
                inner join stg_an__cr_interventions as i
                    on split_part(d.document_id, '#', 1) = i.compte_rendu_uid
                    and try_cast(split_part(d.document_id, '#', 2) as integer)
                        = i.ordre_absolu_seance
                left join (select distinct personne_id, theme_id from mart_elus_prises_de_position)
                    as p on d.acteur_id = p.personne_id and d.theme_id = p.theme_id
                where d.type_acteur = 'personne' and p.theme_id is null
                    and len(string_split(i.texte, ' ')) >= {MIN_MOTS_EXTRAIT}
                qualify row_number() over (
                    partition by d.acteur_id, d.theme_id order by d.jour desc, d.document_id
                ) <= {N_EXTRAITS}
                order by d.acteur_id, d.theme_id, d.jour desc, d.document_id"""
        )
    )
    for e in elus:
        ref = e[0]
        siens, groupe = chaine_votes(votes[ref], rang_scrutin)
        cites = []
        for theme, jour, doc, texte in extraits[ref]:
            cite = extrait(texte, motifs[rang_theme[theme]])
            if cite:
                cites.append([rang_theme[theme], jour, doc, cite])
        taille += ecrire(
            dossier / f"{ref}.js",
            "elu",
            {
                "id": ref,
                "civilite": e[1],
                "premier_jour": e[10],
                "dernier_jour": e[11],
                "qualite": e[13],
                "commission": e[14],
                # kind, short name, full name, first day, last day
                "fonctions": fonctions[ref],
                "votes": siens,
                "votes_groupe": groupe,
                # text, 1 when first signatory
                "signatures": sorted(
                    [rang_texte[uid], int(role == "auteur")] for uid, role in signatures[ref]
                ),
                # theme (-1: all), month, in Government, number
                "passages": [
                    [rang_theme.get(t, -1), rang_mois(mois), int(gouv), n]
                    for t, mois, gouv, n in passages[ref]
                ],
                # day, paragraph, kind of wording, sentence, in Government, themes
                "phrases": [
                    [jour, doc, type_, phrase, int(gouv), [rang_theme[t] for t in th]]
                    for jour, doc, type_, phrase, gouv, th in phrases[ref]
                ],
                # theme, day, paragraph, quote
                "extraits": cites,
            },
        )
    rangs = Rangs({e[0]: i for i, e in enumerate(elus)}, rang_scrutin, rang_texte, rang_theme)
    return rangs, taille
