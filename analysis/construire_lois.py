"""Data of the "Lois" tab of the website: one index and one file per law.

Called by construire_site.py. Everything comes from the dbt marts (mart_lois,
mart_lois_scrutins, mart_lois_votes_groupes) and from the votes of each deputy; the page
(site/lois.js) only draws. Rows are written as short arrays, in the order given in the
comments, to keep the files light.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Callable
from datetime import date
from pathlib import Path

import duckdb

MAX_EXPOSE = 3500  # characters of the statement of reasons shown on the page
POSITIONS = {"pour": "p", "contre": "c", "abstention": "a", "non_votant": "n"}
NOMS_LIENS = {"vie-publique.fr": "vie_publique"}


def debut_expose(
    paragraphes: list[str] | None, maximum: int = MAX_EXPOSE
) -> tuple[list[str], bool]:
    """First paragraphs of a text, whole ones up to the maximum; True when some are left out.

    The salutation is dropped; a first paragraph longer than the maximum is kept alone.
    """
    texte = [p for p in paragraphes or [] if not p.lower().startswith("mesdames, messieurs")]
    garde, total = [], 0
    for p in texte:
        if garde and total + len(p) > maximum:
            break
        garde.append(p)
        total += len(p)
    return garde, len(garde) < len(texte)


def liens_utiles(liens: str | None) -> dict[str, str]:
    """Links of the Légifrance file worth showing: the explanation of vie-publique.fr."""
    trouves = {}
    for lien in json.loads(liens or "[]"):
        for hote, nom in NOMS_LIENS.items():
            if hote in (lien.get("url") or ""):
                trouves.setdefault(nom, lien["url"])
    return trouves


def par_cle(lignes: list[tuple]) -> dict:
    """Rows grouped by their first column, which is removed."""
    groupes = defaultdict(list)
    for cle, *reste in lignes:
        groupes[cle].append(reste)
    return groupes


def construire_lois(
    con: duckdb.DuckDBPyConnection, dossier: Path, ecrire: Callable[[Path, str, object], int]
) -> tuple[int, int]:
    """Write donnees/lois/*.js; gives the number of laws and the bytes written."""

    def q(sql: str) -> list[tuple]:
        return con.execute(sql).fetchall()

    lois = q(
        """select l.numero, l.titre, l.objet, l.date_loi, l.date_publication,
                  l.accord_international, l.origine, l.chambre_depot, l.date_depot,
                  l.mode_adoption, l.date_decision, l.chambre_decision, l.scrutin_final,
                  s.nb_pour, s.nb_contre, s.nb_abstentions, l.n_scrutins, l.n_amendements,
                  l.url_legifrance, l.url_dossier_an, l.url_dossier_senat,
                  l.expose_motifs, cast(l.liens as varchar), l.titre_dossier,
                  l.resume, l.resume_url, l.resume_date, l.resume_avant_promulgation
           from mart_lois l left join mart_lois_scrutins s on s.scrutin_uid = l.scrutin_final
           order by l.date_loi desc, cast(split_part(l.numero, '-', 2) as integer) desc"""
    )
    # authors of the first text, with their group that day
    auteurs = par_cle(
        q(
            """with a as (
                   select numero, date_depot, unnest(initiateurs) as acteur_ref,
                          generate_subscripts(initiateurs, 1) as rang
                   from mart_lois where origine = 'proposition')
               select a.numero, a.acteur_ref, p.prenom || ' ' || p.nom,
                      -- the codes of the Senate groups mean little: their political family
                      arg_max(if(m.type_organe = 'GP', m.organe_libelle_abrege,
                                 replace(f.famille, ' (Sénat)', '')), m.date_debut),
                      arg_max(case when m.type_organe = 'GP' then 'Assemblée nationale'
                                   when f.famille is not null then 'Sénat' end, m.date_debut)
               from a
               inner join stg_an__acteurs p using (acteur_ref)
               left join stg_an__mandats m on m.acteur_ref = a.acteur_ref
                   and m.type_organe in ('GP', 'GROUPESENAT') and m.date_debut <= a.date_depot
                   and (m.date_fin is null or m.date_fin >= a.date_depot)
               left join familles_politiques f on f.etiquette = m.organe_libelle_abrege
               group by a.numero, a.rang, a.acteur_ref, p.prenom, p.nom
               order by a.numero, a.rang"""
        )
    )
    etapes = par_cle(
        q(
            """select e.numero, e.date_etape, e.type_etape, e.chambre, e.lecture, e.resultat
               from int_lois__etapes e
               order by e.numero, e.date_etape, e.type_etape = 'promulgation', e.ordre"""
        )
    )
    scrutins = par_cle(
        q(
            """select loi_numero, scrutin_uid, scrutin_numero, legislature, date_scrutin,
                      type_scrutin, titre, resultat, nb_votants, nb_pour, nb_contre, nb_abstentions
               from mart_lois_scrutins
               order by loi_numero, date_scrutin desc, scrutin_numero desc"""
        )
    )
    groupes = par_cle(
        q(
            """select scrutin_uid, groupe_ref, groupe_abrege, groupe_nom, ordre, n_pour, n_contre,
                      n_abstention, n_non_votant, nb_membres, position_majoritaire,
                      round(part_alignee, 3)
               from mart_lois_votes_groupes order by scrutin_uid, ordre, groupe_abrege"""
        )
    )
    # votes of each deputy, for the votes on a whole text only
    votes = par_cle(
        q(
            """select v.scrutin_uid, v.acteur_ref, a.prenom || ' ' || a.nom, v.groupe_ref,
                      v.position, v.par_delegation
               from stg_an__votes v
               inner join mart_lois_scrutins s using (scrutin_uid)
               inner join stg_an__acteurs a using (acteur_ref)
               where s.type_scrutin = 'ensemble' and v.groupe_ref <> 'PO0'
               order by v.scrutin_uid, a.nom, a.prenom"""
        )
    )

    # events of the site's chronology dated by a vote on the law: they give its usual name
    evenements = par_cle(
        q(
            """select s.loi_numero, e.libelle, e.date_debut, e.themes
               from int_evenements e
               inner join mart_lois_scrutins s
                   on e.lien_type = 'an_scrutin' and e.lien_ref = s.scrutin_uid
               order by s.loi_numero, e.date_debut"""
        )
    )

    def mots(x: tuple) -> str:
        """Words to search: official wording, title of the file, events of the chronology."""
        return " ".join([x[2], x[23] or "", *(e[0] for e in evenements[x[0]])])

    taille = ecrire(
        dossier / "index.js",
        "lois",
        {
            "genere": date.today(),
            "dernier_scrutin": q("select max(date_scrutin) from stg_an__scrutins")[0][0],
            # number, title, date, international agreement, origin, adoption, for, against,
            # abstentions, words to search, summary
            "lois": [
                [x[0], x[1], x[3], int(x[5]), x[6], x[9], x[13], x[14], x[15], mots(x), x[24]]
                for x in lois
            ],
        },
    )
    for x in lois:
        numero = x[0]
        expose, coupe = debut_expose(x[21])
        siens = scrutins[numero]
        noms_groupes: dict[str, list] = {}
        lignes_scrutins, nominatifs = [], {}
        for uid, num, leg, jour, type_, titre, resultat, *totaux in siens:
            detail = []
            for ref, label, nom, _ordre, *compte, position, part in groupes[uid]:
                noms_groupes.setdefault(ref, [label, nom])
                # group, for, against, abstentions, present without voting, members,
                # majority position, share of the voters who took it
                detail.append([ref, *compte, POSITIONS.get(position), part])
            # id, number, legislature, date, type, title, outcome, voters, for, against,
            # abstentions, groups
            lignes_scrutins.append([uid, num, leg, jour, type_, titre, resultat, *totaux, detail])
            if uid in votes:
                nominatifs[uid] = [
                    # person, name, group, position, by proxy
                    [ref, nom, groupe, POSITIONS[position], int(delegation or 0)]
                    for ref, nom, groupe, position, delegation in votes[uid]
                ]
        taille += ecrire(
            dossier / f"{numero}.js",
            "loi",
            {
                "numero": numero,
                "titre": x[1],
                "objet": x[2],
                "date": x[3],
                "publication": x[4],
                "accord": x[5],
                "origine": x[6],
                "chambre_depot": x[7],
                "depot": x[8],
                # person, name, group that day (or political family), chamber of that group
                "auteurs": auteurs[numero],
                "mode": x[9],
                "decision": x[10],
                "chambre_decision": x[11],
                "final": x[12],
                "urls": {
                    "legifrance": x[18],
                    "an": x[19],
                    "senat": x[20],
                    **liens_utiles(x[22]),
                },
                # summary of vie-publique.fr: text, address, date, written before the law passed
                "resume": list(x[24:28]) if x[24] else None,
                "etapes": etapes[numero],
                "evenements": [
                    [nom, jour, (t or "").split("|")] for nom, jour, t in evenements[numero]
                ],
                "expose": expose,
                "expose_coupe": coupe,
                "groupes": noms_groupes,
                "scrutins": lignes_scrutins,
                "votes": nominatifs,
            },
        )
    return len(lois), taille
