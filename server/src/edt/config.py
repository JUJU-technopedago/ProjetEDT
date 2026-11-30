"""Configuration lue une seule fois depuis les variables d'environnement ``EDT_*``."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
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


# --- Sauvegarde distante (service ``backup``, story 1.5) ------------------------------

BACKUP_PREFIX = "EDT_BACKUP_"


class MissingSettingError(ValueError):
    """Variable obligatoire absente ou invalide ; le message la nomme sans jamais donner sa valeur."""


@dataclass(frozen=True, slots=True)
class BackupSettings:
    """Réglages ``EDT_BACKUP_*`` ; lus à la demande (le service ``server`` ne les exige pas)."""

    region: str
    bucket: str
    access_key_id: str = field(repr=False)
    secret_access_key: str = field(repr=False)
    endpoint_url: str | None = None
    prefix: str = "edt/"
    # Clé publique age (``age1…``) ; inutile pour restaurer.
    recipient: str | None = None
    hour: int = 2
    retention_days: int = 30


def _required(env: dict[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise MissingSettingError(f"{BACKUP_PREFIX}{name.upper()} manquant : le définir dans deploy/.env.")
    return value


def get_backup_settings(*, require_recipient: bool = True) -> BackupSettings:
    """Lit et valide ``EDT_BACKUP_*`` ; lève :class:`MissingSettingError` en nommant la variable.

    ``require_recipient=False`` pour restaurer : seule la clé privée (hors serveur) déchiffre.
    """
    env = {
        key.removeprefix(BACKUP_PREFIX).lower(): value
        for key, value in os.environ.items()
        if key.startswith(BACKUP_PREFIX)
    }
    region = _required(env, "region")
    bucket = _required(env, "bucket")
    access_key_id = _required(env, "access_key_id")
    secret_access_key = _required(env, "secret_access_key")
    recipient: str | None = env.get("recipient", "").strip() or None
    if require_recipient:
        recipient = _required(env, "recipient")
    if recipient is not None and not recipient.startswith("age1"):
        raise MissingSettingError(
            f"{BACKUP_PREFIX}RECIPIENT invalide : attendu une clé publique age (age1…), "
            "cf. « edt backup keygen »."
        )
    # Absent : « edt/ » ; vide : racine du compartiment ; « edt » devient « edt/ ».
    prefix = env["prefix"].strip() if "prefix" in env else "edt/"
    if prefix and not prefix.endswith("/"):
        prefix += "/"
    if prefix.startswith("/"):
        raise MissingSettingError(f"{BACKUP_PREFIX}PREFIX ne doit pas commencer par « / » : {prefix!r}")
    hour = 2
    if env.get("hour", "").strip():
        try:
            hour = int(env["hour"])
        except ValueError:
            hour = -1
        if not 0 <= hour <= 23:
            raise MissingSettingError(
                f"{BACKUP_PREFIX}HOUR doit être une heure UTC entre 0 et 23 : {env['hour']!r}"
            )
    retention_days = 30
    if env.get("retention_days", "").strip():
        try:
            retention_days = _positive_int("backup_retention_days", env["retention_days"])
        except ValueError as exc:
            raise MissingSettingError(str(exc)) from None
    return BackupSettings(
        region=region,
        bucket=bucket,
        access_key_id=access_key_id,
        secret_access_key=secret_access_key,
        endpoint_url=env.get("endpoint_url", "").strip() or None,
        prefix=prefix,
        recipient=recipient,
        hour=hour,
        retention_days=retention_days,
    )
