"""Configuration lue une seule fois depuis les variables d'environnement ``EDT_*``."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

PREFIX = "EDT_"


@dataclass(frozen=True, slots=True)
class Settings:
    """Réglages du serveur."""

    environment: str = "development"


def _read_env() -> dict[str, str]:
    return {
        key.removeprefix(PREFIX).lower(): value
        for key, value in os.environ.items()
        if key.startswith(PREFIX)
    }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Renvoie les réglages ; l'environnement n'est lu qu'au premier appel."""
    env = _read_env()
    overrides: dict[str, str] = {}
    if "environment" in env:
        overrides["environment"] = env["environment"]
    return Settings(**overrides)
