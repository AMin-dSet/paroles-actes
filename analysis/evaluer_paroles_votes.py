"""Check the link between amendment votes and their debates (int_an__scrutins_debats).

Two checks, independent of how the link is built:
  1. coverage: share of public votes on amendments linked to a debate, with the same
     number of voters in the report as in the official vote record;
  2. author test: the vote title names the amendment's first author ("l'amendement
     n° 729 de M. Bentz"). In a correct debate window the author should usually be
     among the speakers (they present the amendment) and vote for it.

Usage:
  python analysis/evaluer_paroles_votes.py
"""

from __future__ import annotations

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.duckdb"


def main() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    print("== Couverture")
    print(
        con.sql(
            """
            with a as (select * from stg_an__scrutins where numero_amendement is not null)
            select
                count(*) as scrutins_amendement,
                count(d.scrutin_uid) as relies_annonce,
                count(*) filter (where d.lien = 'votants_concordants') as votants_concordants,
                count(*) filter (where d.debut_trouve) as avec_fenetre_debat
            from a left join int_an__scrutins_debats d using (scrutin_uid)
            """
        )
    )
    print("== Test de l'auteur (amendements de députés, fenêtre trouvée)")
    print(
        con.sql(
            r"""
            with auteurs as (
                select
                    s.scrutin_uid,
                    lower(strip_accents(regexp_extract(
                        s.titre,
                        ' de (?:M\.|Mme) ([^,(]+?) '
                        || '(?:à l|après l|avant l|au |aux |et les|et l)',
                        1
                    ))) as nom_auteur
                from stg_an__scrutins s
                inner join int_an__scrutins_debats d using (scrutin_uid)
                where d.debut_trouve and regexp_matches(s.titre, ' de (M\.|Mme) ')
            ),
            orateurs as (
                select m.scrutin_uid, m.vote, m.premier_orateur,
                       lower(strip_accents(p.nom)) as nom
                from mart_an_paroles_votes_amendements m
                inner join int_personnes p using (personne_id)
            ),
            t as (
                select a.scrutin_uid,
                       bool_or(o.nom is not null) as auteur_a_parle,
                       any_value(o.vote) as vote_auteur,
                       bool_or(o.premier_orateur) as auteur_premier
                from auteurs a
                left join orateurs o on a.scrutin_uid = o.scrutin_uid
                    and (a.nom_auteur = o.nom or a.nom_auteur like '% ' || o.nom)
                where a.nom_auteur <> ''
                group by a.scrutin_uid
            )
            select
                count(*) as scrutins,
                round(avg(auteur_a_parle::int), 3) as part_auteur_parmi_orateurs,
                round(avg(auteur_premier::int) filter (where auteur_a_parle), 3)
                    as part_auteur_premier_orateur,
                round(avg((vote_auteur = 'pour')::int) filter (where vote_auteur is not null), 3)
                    as part_auteur_vote_pour,
                count(*) filter (where auteur_a_parle and vote_auteur is null)
                    as auteur_parle_sans_vote
            from t
            """
        )
    )
    con.close()


if __name__ == "__main__":
    main()
