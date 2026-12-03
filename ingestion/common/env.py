"""Read API keys from the environment or from the .env file at the repo root.

No dependency: a minimal KEY=VALUE parser. The .env file is git-ignored.
"""

from __future__ import annotations

import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def get_key(name: str) -> str:
    value = os.environ.get(name)
    if not value and ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            key, sep, val = line.partition("=")
            if sep and key.strip() == name and not line.lstrip().startswith("#"):
                value = val.strip().strip('"').strip("'")
                break
    if not value:
        raise SystemExit(
            f"Clé {name} absente : ajoutez-la dans le fichier .env à la racine du dépôt "
            "(modèle : .env.example)."
        )
    return value
