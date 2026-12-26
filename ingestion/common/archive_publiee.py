"""Bring a local copy of a published ZIP archive up to date, downloading what changed only.

The Assemblée publishes each data set as one archive of thousands of small files, several
times a day, even when nothing or almost nothing is new. A ZIP ends with a table of its
files and their checksums (CRC): the table is read alone (HTTP Range), compared with the
local copy, and only the new or changed files are downloaded. The new copy is laid out as
the published archive: the same table, and each file at the place the table gives.

The whole archive is downloaded when there is no local copy yet, when too much changed, or
when the server or the copy does not allow the partial way. In every case the checksum of
each file is verified before the new copy takes the place of the old one.
"""

from __future__ import annotations

import hashlib
import io
import re
import time
import zipfile
import zlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

import requests

USER_AGENT = "paroles-actes/0.1 (+https://github.com/AMin-dSet/paroles-actes)"
FIN = 1 << 16  # bytes read first: enough to find the table
ECART = 1 << 16  # changed files closer than this are read in one request
PLAGES_MAX = 100  # requests; beyond, or for half of the archive, it is read whole
ESSAIS = 3  # the server sometimes cuts long downloads


class PasEnPartie(Exception):
    """The archive must be downloaded whole; the message says why."""


@dataclass(frozen=True)
class Bloc:
    """A file in an archive, with its header: bytes debut to fin (not included)."""

    nom: str
    crc: int
    compresse: int
    debut: int
    fin: int

    def comme(self, autre: Bloc | None) -> bool:
        return autre is not None and (self.crc, self.compresse, self.fin - self.debut) == (
            autre.crc,
            autre.compresse,
            autre.fin - autre.debut,
        )


def blocs(z: zipfile.ZipFile) -> list[Bloc]:
    infos = sorted(z.infolist(), key=lambda i: i.header_offset)
    bornes = [0, *(i.header_offset for i in infos[1:]), z.start_dir]
    return [
        Bloc(i.filename, i.CRC, i.compress_size, debut, fin)
        for i, debut, fin in zip(infos, bornes, bornes[1:], strict=False)
    ]


def reessayer[T](lire: Callable[[], T], pause: float = 10) -> T:
    for essai in range(1, ESSAIS):
        try:
            return lire()
        except (
            requests.ConnectionError,
            requests.Timeout,
            requests.exceptions.ChunkedEncodingError,
        ) as e:
            print(f"[warn] téléchargement interrompu, essai {essai} : {e}")
            time.sleep(pause * essai)
    return lire()


class Distante:
    """A published archive, for zipfile: it reads the table, at the end, going backwards."""

    def __init__(self, url: str) -> None:
        self.session = requests.Session()  # one connection for all the ranges
        self.url, self.etag, self.recu = url, None, 0
        self.octets = self.lire(f"-{FIN}")
        self.debut = self.taille - len(self.octets)  # what is here goes from there to the end
        self.position = 0

    def lire(self, plage: str) -> bytes:
        """Bytes of a range, all from the same publication."""

        def une_fois() -> bytes:
            entetes = {
                "User-Agent": USER_AGENT,
                "Accept-Encoding": "identity",
                "Range": f"bytes={plage}",
            }
            if self.etag:
                entetes["If-Range"] = self.etag
            with self.session.get(self.url, stream=True, timeout=60, headers=entetes) as r:
                r.raise_for_status()
                total = re.fullmatch(r"bytes \d+-\d+/(\d+)", r.headers.get("Content-Range", ""))
                if r.status_code != 206 or not total:
                    raise PasEnPartie(
                        "publiée à nouveau pendant la lecture"
                        if self.etag
                        else "le serveur ne donne pas de partie de fichier"
                    )
                if "ETag" not in r.headers:
                    raise PasEnPartie("le serveur n'identifie pas la publication")
                self.taille, self.etag = int(total[1]), r.headers["ETag"]
                return r.content

        octets = reessayer(une_fois)
        self.recu += len(octets)
        return octets

    def seek(self, position: int, depuis: int = io.SEEK_SET) -> int:
        self.position = position + {io.SEEK_SET: 0, io.SEEK_END: self.taille}[depuis]
        return self.position

    def tell(self) -> int:
        return self.position

    def read(self, n: int = -1) -> bytes:
        if self.position < self.debut:
            self.octets = self.lire(f"{self.position}-{self.debut - 1}") + self.octets
            self.debut = self.position
        i = self.position - self.debut
        lus = self.octets[i:] if n < 0 else self.octets[i : i + n]
        self.position += len(lus)
        return lus


def regrouper(a_lire: Iterable[Bloc]) -> list[tuple[int, int]]:
    """Ranges to ask for: neighbouring files together."""
    plages: list[tuple[int, int]] = []
    for b in a_lire:
        if plages and b.debut - plages[-1][1] <= ECART:
            plages[-1] = (plages[-1][0], b.fin)
        else:
            plages.append((b.debut, b.fin))
    return plages


def verifier(chemin: Path) -> None:
    with zipfile.ZipFile(chemin) as z:
        try:
            abime = z.testzip()
        except (zlib.error, EOFError) as e:
            raise zipfile.BadZipFile(f"contenu illisible ({e})") from e
        if abime:
            raise zipfile.BadZipFile(f"{abime} abîmé")


def completer(url: str, base: Path, dest: Path) -> None:
    """Write dest, the published archive, from base and the files that are not in it."""
    distante = Distante(url)
    with zipfile.ZipFile(distante) as z:
        publies, table = blocs(z), distante.octets[z.start_dir - distante.debut :]
    with zipfile.ZipFile(base) as z:
        locaux = {b.nom: b for b in blocs(z)}
    a_lire = [b for b in publies if not b.comme(locaux.get(b.nom))]
    plages = regrouper(a_lire)
    if len(plages) > PLAGES_MAX or sum(f - d for d, f in plages) > distante.taille / 2:
        raise PasEnPartie(f"{len(a_lire)} fichiers nouveaux ou modifiés sur {len(publies)}")
    lues = {d: distante.lire(f"{d}-{f - 1}") for d, f in plages}
    tmp = dest.with_name(dest.name + ".part")
    with open(base, "rb") as copie, open(tmp, "wb") as sortie:
        for b in publies:
            if b.comme(local := locaux.get(b.nom)):
                copie.seek(local.debut)
                sortie.write(copie.read(local.fin - local.debut))
            else:
                d = max(x for x in lues if x <= b.debut)
                sortie.write(lues[d][b.debut - d : b.fin - d])
        sortie.write(table)
    verifier(tmp)
    tmp.replace(dest)
    print(
        f"[archive] {dest.name} : {len(a_lire)} fichiers nouveaux ou modifiés sur {len(publies)}, "
        f"{distante.recu / 1e6:.1f} Mo lus sur {distante.taille / 1e6:.1f}"
    )


def telecharger(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")

    def une_fois() -> None:
        with requests.get(url, stream=True, timeout=300, headers={"User-Agent": USER_AGENT}) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for morceau in r.iter_content(chunk_size=1 << 20):
                    f.write(morceau)

    reessayer(une_fois)
    verifier(tmp)
    tmp.replace(dest)


def synchroniser(url: str, dest: Path, base: Path | None = None) -> None:
    """Make dest the published archive. base: earlier copy to start from (default: dest)."""
    base = base or dest
    try:
        if not base.exists():
            raise PasEnPartie("pas encore de copie")
        completer(url, base, dest)
    except (PasEnPartie, zipfile.BadZipFile) as e:
        print(f"[archive] {dest.name} : téléchargée en entier, {e}")
        telecharger(url, dest)


def empreinte(archives: Iterable[Path]) -> str:
    """Changes when a file of the archives does, not when they are only published again."""
    h = hashlib.sha256()
    for chemin in archives:
        with zipfile.ZipFile(chemin) as z:
            for ligne in sorted(f"{i.filename} {i.CRC:08x}\n" for i in z.infolist()):
                h.update(ligne.encode())
    return h.hexdigest()[:16]
