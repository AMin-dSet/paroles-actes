"""Ingest public roll-call votes (scrutins publics) of the Assemblée nationale into DuckDB.

Creates three raw tables in data/warehouse.duckdb:
  - raw_an_scrutins : one row per roll call (date, title, result, counts)
  - raw_an_votes    : one row per individual vote (actor x roll call x position)
  - raw_an_scrutins_groupes : size of each group on the day of each roll call
  - raw_an_organes  : parliamentary group labels (optional, see --no-organes)
  - raw_an_organes_tous, raw_an_acteurs, raw_an_mandats : every organe, person
    (deputies, senators, ministers of the legislature) and mandate of AMO20

Source: https://data.assemblee-nationale.fr/travaux-parlementaires/votes
Licence: Licence Ouverte / Open Licence (Etalab).

Usage:
  python ingestion/votes/an_scrutins.py
  python ingestion/votes/an_scrutins.py                    # 16th and 17th legislatures
  python ingestion/votes/an_scrutins.py --legislatures 17  # one legislature only
  python ingestion/votes/an_scrutins.py --force            # re-download
  python ingestion/votes/an_scrutins.py --zip path.zip     # use a local zip
  python ingestion/votes/an_scrutins.py --no-organes
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import duckdb
import pandas as pd
import requests

SCRUTINS_URL = (
    "https://data.assemblee-nationale.fr/static/openData/repository/{leg}/loi/"
    "scrutins/Scrutins.json.zip"
)
# AMO20 = deputies, senators and ministers of the legislature with all their
# mandates and organes, including groups dissolved or renamed during the
# legislature. AMO10 only has sitting deputies. AMO30 (all actors since the 11th
# legislature, under .../amo/tous_acteurs_mandats_organes_xi_legislature/) is
# much larger and only needed for multi-legislature history.
ORGANES_URL = (
    "https://data.assemblee-nationale.fr/static/openData/repository/{leg}/amo/"
    "deputes_senateurs_ministres_legislature/"
    "AMO20_dep_sen_min_tous_mandats_et_organes.json.zip"
)

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "warehouse.duckdb"

POSITIONS = {
    "pours": "pour",
    "contres": "contre",
    "abstentions": "abstention",
    "nonVotants": "non_votant",
}


def as_list(x):
    """AN JSON yields a dict for a single element, a list otherwise, or null."""
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def to_int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def download(url: str, dest: Path, force: bool) -> Path:
    if dest.exists() and not force:
        print(f"[skip] {dest.name} déjà présent (utilisez --force pour retélécharger)")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"[download] {url}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    tmp.replace(dest)  # never leave a truncated file under the final name
    return dest


def parse_scrutin(payload: dict):
    s = payload.get("scrutin", payload)
    uid = s.get("uid")
    synth = s.get("syntheseVote") or {}
    decompte = synth.get("decompte") or {}
    dossier = (s.get("objet") or {}).get("dossierLegislatif") or {}
    scrutin_row = {
        "scrutin_uid": uid,
        "numero": to_int(s.get("numero")),
        "date_scrutin": s.get("dateScrutin"),
        "legislature": to_int(s.get("legislature")),
        # same id as seanceRef in the sitting reports (raw_an_cr_seances.seance_ref)
        "seance_ref": s.get("seanceRef"),
        "dossier_ref": dossier.get("dossierRef"),
        "dossier_libelle": dossier.get("libelle"),
        "titre": s.get("titre"),
        "type_vote": (s.get("typeVote") or {}).get("codeTypeVote"),
        "sort": (s.get("sort") or {}).get("code"),
        "nb_votants": to_int(synth.get("nombreVotants")),
        "nb_pour": to_int(decompte.get("pour")),
        "nb_contre": to_int(decompte.get("contre")),
        "nb_abstentions": to_int(decompte.get("abstentions")),
    }

    vote_rows = []
    organe = (s.get("ventilationVotes") or {}).get("organe") or {}
    for groupe in as_list((organe.get("groupes") or {}).get("groupe")):
        groupe_ref = groupe.get("organeRef")
        nominatif = (groupe.get("vote") or {}).get("decompteNominatif") or {}
        for key, position in POSITIONS.items():
            bloc = nominatif.get(key) or {}
            for votant in as_list(bloc.get("votant")):
                vote_rows.append(
                    {
                        "scrutin_uid": uid,
                        "groupe_ref": groupe_ref,
                        "acteur_ref": votant.get("acteurRef"),
                        "mandat_ref": votant.get("mandatRef"),
                        "position": position,
                        "par_delegation": str(votant.get("parDelegation", "")).lower() == "true",
                        "cause_position": votant.get("causePositionVote"),
                    }
                )
    return scrutin_row, vote_rows


def parse_groupes(payload: dict) -> list[dict]:
    """Number of members of each group on the day of the roll call."""
    s = payload.get("scrutin", payload)
    organe = (s.get("ventilationVotes") or {}).get("organe") or {}
    return [
        {
            "scrutin_uid": s.get("uid"),
            "groupe_ref": g.get("organeRef"),
            "nb_membres": to_int(g.get("nombreMembresGroupe")),
        }
        for g in as_list((organe.get("groupes") or {}).get("groupe"))
    ]


def load_scrutins(zip_path: Path):
    scrutins, votes, groupes = [], [], []
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".json")]
        print(f"[parse] {len(names)} fichiers JSON dans {zip_path.name}")
        for name in names:
            with z.open(name) as f:
                payload = json.load(f)
            s_row, v_rows = parse_scrutin(payload)
            scrutins.append(s_row)
            votes.extend(v_rows)
            groupes += parse_groupes(payload)
    return pd.DataFrame(scrutins), pd.DataFrame(votes), pd.DataFrame(groupes)


def load_organes(zip_path: Path, legislature: int) -> pd.DataFrame:
    rows = {}
    with zipfile.ZipFile(zip_path) as z:
        for name in (n for n in z.namelist() if n.lower().endswith(".json")):
            if "organe" not in name:
                continue
            with z.open(name) as f:
                payload = json.load(f)
            # Aggregated file: export.organes.organe ; otherwise one organe per file
            organes = ((payload.get("export") or {}).get("organes") or {}).get("organe")
            if organes is None and "organe" in payload:
                organes = payload["organe"]
            for o in as_list(organes):
                if o.get("codeType") != "GP":
                    continue
                rows[o.get("uid")] = {
                    "organe_ref": o.get("uid"),
                    "libelle": o.get("libelle"),
                    "libelle_abrege": o.get("libelleAbrev") or o.get("libelleAbrege"),
                    "legislature": to_int(o.get("legislature")) or legislature,
                    "date_debut": (o.get("viMoDe") or {}).get("dateDebut"),
                    "date_fin": (o.get("viMoDe") or {}).get("dateFin"),
                }
    return pd.DataFrame(list(rows.values()))


def load_organes_tous(zip_path: Path) -> pd.DataFrame:
    """Every organe of AMO20 (groups, parties, government, Senate, committees...)."""
    rows = []
    with zipfile.ZipFile(zip_path) as z:
        for name in (n for n in z.namelist() if "/organe/" in n and n.endswith(".json")):
            o = json.loads(z.read(name)).get("organe") or {}
            rows.append(
                {
                    "organe_ref": o.get("uid"),
                    "code_type": o.get("codeType"),
                    "libelle": o.get("libelle"),
                    "libelle_abrege": o.get("libelleAbrev") or o.get("libelleAbrege"),
                    "date_debut": (o.get("viMoDe") or {}).get("dateDebut"),
                    "date_fin": (o.get("viMoDe") or {}).get("dateFin"),
                }
            )
    return pd.DataFrame(rows)


def load_acteurs(zip_path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """People of AMO20 (deputies, senators, ministers) and all their mandates."""
    acteurs, mandats = [], []
    with zipfile.ZipFile(zip_path) as z:
        for name in (n for n in z.namelist() if "/acteur/" in n and n.endswith(".json")):
            a = json.loads(z.read(name)).get("acteur") or {}
            uid = (a.get("uid") or {}).get("#text")
            ident = (a.get("etatCivil") or {}).get("ident") or {}
            naissance = (a.get("etatCivil") or {}).get("infoNaissance") or {}
            acteurs.append(
                {
                    "acteur_ref": uid,
                    "civilite": ident.get("civ"),
                    "prenom": ident.get("prenom"),
                    "nom": ident.get("nom"),
                    "date_naissance": naissance.get("dateNais"),
                }
            )
            for m in as_list((a.get("mandats") or {}).get("mandat")):
                organes = as_list((m.get("organes") or {}).get("organeRef"))
                lieu = (m.get("election") or {}).get("lieu") or {}  # deputies only
                mandats.append(
                    {
                        "mandat_ref": m.get("uid"),
                        "acteur_ref": uid,
                        "type_organe": m.get("typeOrgane"),
                        "organe_ref": organes[0] if organes else None,
                        "legislature": to_int(m.get("legislature")),
                        "date_debut": m.get("dateDebut"),
                        "date_fin": m.get("dateFin"),
                        "qualite": (m.get("infosQualite") or {}).get("codeQualite"),
                        "departement": lieu.get("departement"),
                        "num_departement": lieu.get("numDepartement"),
                        "num_circo": to_int(lieu.get("numCirco")),
                    }
                )
    return pd.DataFrame(acteurs), pd.DataFrame(mandats)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--legislatures",
        default="16,17",
        help="législatures chargées ensemble, séparées par des virgules (défaut : 16,17)",
    )
    ap.add_argument("--zip", type=Path, help="zip local de scrutins (une seule législature)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-organes", action="store_true")
    ap.add_argument("--db", type=Path, default=DB_PATH)
    args = ap.parse_args()
    legislatures = [int(x) for x in args.legislatures.split(",")]
    if args.zip and len(legislatures) > 1:
        ap.error("--zip ne s'utilise qu'avec une seule législature (--legislatures 17)")

    all_scrutins, all_votes, all_groupes = [], [], []
    for leg in legislatures:
        zip_path = args.zip or download(
            SCRUTINS_URL.format(leg=leg), RAW_DIR / f"Scrutins_{leg}.json.zip", args.force
        )
        df_s, df_v, df_g = load_scrutins(zip_path)
        print(f"[ok] législature {leg} : {len(df_s)} scrutins, {len(df_v)} votes nominatifs")
        all_scrutins.append(df_s)
        all_votes.append(df_v)
        all_groupes.append(df_g)
    df_scrutins = pd.concat(all_scrutins, ignore_index=True)  # noqa: F841 (read by DuckDB)
    df_votes = pd.concat(all_votes, ignore_index=True)  # noqa: F841
    df_groupes = pd.concat(all_groupes, ignore_index=True)  # noqa: F841

    args.db.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(args.db))
    con.execute("CREATE OR REPLACE TABLE raw_an_scrutins AS SELECT * FROM df_scrutins")
    con.execute("CREATE OR REPLACE TABLE raw_an_votes AS SELECT * FROM df_votes")
    con.execute("CREATE OR REPLACE TABLE raw_an_scrutins_groupes AS SELECT * FROM df_groupes")

    if not args.no_organes:
        try:
            organes, organes_tous, acteurs, mandats = [], [], [], []
            for leg in legislatures:
                org_zip = download(
                    ORGANES_URL.format(leg=leg),
                    RAW_DIR / f"AMO20_organes_{leg}.json.zip",
                    args.force,
                )
                organes.append(load_organes(org_zip, leg))
                organes_tous.append(load_organes_tous(org_zip))
                a, m = load_acteurs(org_zip)
                acteurs.append(a)
                mandats.append(m)
            # A person, a mandate or an organe present in several AMO20 exports (one per
            # legislature) is kept once; the latest export wins.
            df_organes = pd.concat(organes).drop_duplicates("organe_ref", keep="last")  # noqa: F841
            df_organes_tous = pd.concat(organes_tous).drop_duplicates(  # noqa: F841
                "organe_ref", keep="last"
            )
            df_acteurs = pd.concat(acteurs).drop_duplicates("acteur_ref", keep="last")
            df_mandats = pd.concat(mandats).drop_duplicates("mandat_ref", keep="last")
            con.execute("CREATE OR REPLACE TABLE raw_an_organes AS SELECT * FROM df_organes")
            con.execute(
                "CREATE OR REPLACE TABLE raw_an_organes_tous AS SELECT * FROM df_organes_tous"
            )
            con.execute("CREATE OR REPLACE TABLE raw_an_acteurs AS SELECT * FROM df_acteurs")
            con.execute("CREATE OR REPLACE TABLE raw_an_mandats AS SELECT * FROM df_mandats")
            print(
                f"[ok] {len(df_organes)} groupes politiques, {len(df_acteurs)} personnes, "
                f"{len(df_mandats)} mandats, {len(df_organes_tous)} organes"
            )
            # PO0 is not a group: roll calls without breakdown by group (see docs/sources.md)
            missing = con.execute(
                "SELECT DISTINCT groupe_ref FROM raw_an_votes "
                "WHERE groupe_ref NOT IN (SELECT organe_ref FROM raw_an_organes) "
                "AND groupe_ref <> 'PO0' ORDER BY 1"
            ).fetchall()
            if missing:
                codes = ", ".join(m[0] for m in missing)
                print(f"[warn] groupes sans libellé : {codes}", file=sys.stderr)
        except Exception as exc:  # the script stays usable without labels
            print(f"[warn] libellés des groupes non chargés : {exc}", file=sys.stderr)
            print("       Les groupes seront affichés par leur code (PO...).", file=sys.stderr)

    con.close()
    print(f"[done] base : {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
