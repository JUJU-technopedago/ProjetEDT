"""Sauvegarde cohérente de la base (API ``backup`` de SQLite) avant une migration."""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

logger = logging.getLogger("edt.db")

BACKUP_DIR_NAME = "backups"
PREFIX = "pre-migration-"
SUFFIX = ".sqlite"
TIMESTAMP_FORMAT = "%Y%m%dT%H%M%S%fZ"
KEEP = 10


class MigrationBackupError(RuntimeError):
    """La copie de sécurité a échoué : la migration ne doit pas avoir lieu."""


def backup_dir(database_path: Path) -> Path:
    return database_path.parent / BACKUP_DIR_NAME


def _timestamp(path: Path) -> str:
    # pre-migration-<révision>-<horodatage>.sqlite : l'horodatage suit le dernier « - ».
    return path.name.removesuffix(SUFFIX).rsplit("-", 1)[-1]


def _revision(path: Path) -> str:
    return path.name.removeprefix(PREFIX).removesuffix(SUFFIX).rsplit("-", 1)[0]


def _to_delete(backups: list[Path], keep: int) -> list[Path]:
    """Au-delà des ``keep`` plus récentes, sauf la plus récente de chaque révision.

    Ainsi des copies répétées d'une révision n'évincent jamais la seule copie
    d'un schéma antérieur.
    """
    latest_per_revision = {_revision(p): p for p in backups}  # ordre croissant : la dernière gagne
    protected = set(latest_per_revision.values())
    excess = len(backups) - keep
    deletable = [p for p in backups if p not in protected]
    return deletable[: max(excess, 0)]


def consistent_copy(database_path: Path, target: Path) -> None:
    """Copie cohérente (API ``backup`` de SQLite) vers ``.partial`` puis renommage en ``target``.

    Lève ``OSError`` ou ``sqlite3.Error`` ; aucun fichier partiel n'est laissé.
    """
    partial = target.with_name(target.name + ".partial")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not database_path.is_file():
            raise FileNotFoundError(f"base introuvable : {database_path}")
        source = sqlite3.connect(database_path)
        try:
            destination = sqlite3.connect(partial)
            try:
                source.backup(destination)
            finally:
                destination.close()
        finally:
            source.close()
        partial.replace(target)
    except BaseException:
        try:
            partial.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def list_backups(database_path: Path) -> list[Path]:
    """Copies avant migration, de la plus ancienne à la plus récente."""
    folder = backup_dir(database_path)
    if not folder.is_dir():
        return []
    return sorted(folder.glob(f"{PREFIX}*{SUFFIX}"), key=lambda p: (_timestamp(p), p.name))


def backup_before_migration(
    database_path: Path,
    revision: str | None,
    now: datetime | None = None,
    keep: int = KEEP,
) -> Path:
    """Copie ``database_path`` dans ``backups/`` et ne garde que les ``keep`` plus récentes.

    Lève :class:`MigrationBackupError` si la copie échoue (aucun fichier partiel laissé).
    """
    stamp = (now or datetime.now(UTC)).astimezone(UTC).strftime(TIMESTAMP_FORMAT)
    folder = backup_dir(database_path)
    target = folder / f"{PREFIX}{revision or 'aucune'}-{stamp}{SUFFIX}"
    try:
        consistent_copy(database_path, target)
    except (OSError, sqlite3.Error) as exc:
        raise MigrationBackupError(
            f"Sauvegarde avant migration impossible vers {target} : {exc}. "
            "Migration annulée, la base n'a pas été modifiée."
        ) from exc

    logger.info(
        "sauvegarde avant migration",
        extra={"backup": target.name, "revision": revision or "aucune"},
    )
    for old in _to_delete(list_backups(database_path), keep):
        try:
            old.unlink()
        except OSError:
            logger.warning("ancienne sauvegarde non supprimée", extra={"backup": old.name})
    return target
