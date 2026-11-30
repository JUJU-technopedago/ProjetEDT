"""Configuration lue une seule fois depuis les variables d'environnement ``EDT_*``."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PREFIX = "EDT_"

# Relatif au dossier courant au moment du premier ``get_settings()``.
DEFAULT_DATABASE_PATH = Path("data") / "edt.sqlite"


@dataclass(frozen=True, slots=True)
class Settings:
    """Réglages du serveur."""

    environment: str = "development"
    database_path: Path = DEFAULT_DATABASE_PATH
    session_ttl_hours: int = 8
    # Dossier de la SPA compilée ; ``None`` : rien n'est servi hors ``/api`` (dev avec Vite).
    spa_dir: Path | None = None

    @property
    def is_development(self) -> bool:
        return self.environment == "development"


def _read_env() -> dict[str, str]:
    return {
        key.removeprefix(PREFIX).lower(): value
        for key, value in os.environ.items()
        if key.startswith(PREFIX)
    }


def _positive_int(name: str, value: str) -> int:
    try:
        parsed = int(value)
    except ValueError:
        raise ValueError(f"{PREFIX}{name.upper()} doit être un entier : {value!r}") from None
    if parsed <= 0:
        raise ValueError(f"{PREFIX}{name.upper()} doit être strictement positif : {value!r}")
    return parsed


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Renvoie les réglages ; l'environnement n'est lu qu'au premier appel."""
    env = _read_env()
    overrides: dict[str, object] = {}
    if "environment" in env:
        overrides["environment"] = env["environment"]
    database_path = Path(env["database_path"]) if env.get("database_path") else DEFAULT_DATABASE_PATH
    # Résolu une seule fois : les changements ultérieurs de dossier courant sont sans effet.
    overrides["database_path"] = database_path.resolve()
    if env.get("spa_dir"):
        overrides["spa_dir"] = Path(env["spa_dir"]).resolve()
    if "session_ttl_hours" in env:
        overrides["session_ttl_hours"] = _positive_int(
            "session_ttl_hours", env["session_ttl_hours"]
        )
    return Settings(**overrides)  # type: ignore[arg-type]
