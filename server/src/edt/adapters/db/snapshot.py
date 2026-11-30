"""La base vue par la sauvegarde distante et la restauration (port ``BackupDatabase``)."""

from __future__ import annotations

import os
import shutil
import sqlite3
from pathlib import Path

from alembic.script import ScriptDirectory

from edt.adapters.db.backup import SUFFIX, backup_dir, consistent_copy
from edt.adapters.db.engine import (
    DatabaseNewerThanCodeError,
    alembic_config,
    check_revision_known,
)
from edt.domain.ports import BackupRejectedError, DatabaseCopyError

PRE_RESTORE_PREFIX = "pre-restore-"


def read_revision(path: Path) -> str | None:
    """Révision Alembic d'un fichier SQLite (``None`` sans table ``alembic_version``)."""
    connection = sqlite3.connect(path)
    try:
        exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'alembic_version'"
        ).fetchone()
        if not exists:
            return None
        row = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        return row[0] if row else None
    finally:
        connection.close()


def _fsync(path: Path) -> None:
    # Ouverture en écriture : Windows refuse fsync sur un descripteur en lecture seule.
    with path.open("r+b") as handle:
        os.fsync(handle.fileno())


class SqliteBackupDatabase:
    def __init__(self, database_path: Path) -> None:
        self._path = database_path

    def work_dir(self) -> Path:
        folder = backup_dir(self._path)
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def snapshot(self, destination: Path) -> str | None:
        try:
            consistent_copy(self._path, destination)
            return read_revision(destination)
        except (OSError, sqlite3.Error) as exc:
            raise DatabaseCopyError(f"copie cohérente de la base impossible : {exc}") from exc

    def validate(self, candidate: Path) -> str | None:
        try:
            connection = sqlite3.connect(candidate)
            try:
                result = connection.execute("PRAGMA integrity_check").fetchall()
            finally:
                connection.close()
        except sqlite3.Error as exc:
            raise BackupRejectedError(f"Copie illisible (pas une base SQLite valide) : {exc}.") from exc
        if result != [("ok",)]:
            raise BackupRejectedError(
                "Copie altérée : PRAGMA integrity_check a échoué "
                f"({'; '.join(str(r[0]) for r in result[:3])})."
            )
        try:
            revision = read_revision(candidate)
        except sqlite3.Error as exc:
            raise BackupRejectedError(f"Révision de la copie illisible : {exc}.") from exc
        if revision is None:
            raise BackupRejectedError(
                "Copie refusée : pas une base de l'application (aucune table alembic_version)."
            )
        try:
            check_revision_known(ScriptDirectory.from_config(alembic_config()), revision)
        except DatabaseNewerThanCodeError as exc:
            raise BackupRejectedError(
                f"Copie plus récente que ce code (révision {revision} inconnue de cette version) : "
                "utiliser la version de l'application qui l'a produite."
            ) from exc
        return revision

    def local_backup(self, name: str) -> Path:
        folder = backup_dir(self._path).resolve()
        requested = Path(name)
        candidate = (folder / requested.name).resolve()
        # Un chemin complet n'est accepté que s'il désigne un fichier de backups/.
        if requested.name != name and requested.resolve() != candidate:
            raise BackupRejectedError(f"Seuls les fichiers de {folder} peuvent être restaurés.")
        if not candidate.name.endswith(SUFFIX) or not candidate.is_file():
            raise BackupRejectedError(f"Copie locale introuvable : {candidate}.")
        return candidate

    def _set_aside_path(self, stamp: str) -> Path:
        folder = backup_dir(self._path)
        target = folder / f"{PRE_RESTORE_PREFIX}{stamp}{SUFFIX}"
        counter = 1
        while target.exists():
            target = folder / f"{PRE_RESTORE_PREFIX}{stamp}-{counter}{SUFFIX}"
            counter += 1
        return target

    def _raw_copy(self, target: Path) -> list[tuple[Path, str]]:
        """Copie brute (base, ``-wal``, ``-shm``) vers ``target`` ; renvoie (copie, suffixe)."""
        copied: list[tuple[Path, str]] = []
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            for suffix in ("", "-wal", "-shm"):
                source = self._path.with_name(self._path.name + suffix)
                if suffix and not source.is_file():
                    continue
                copy = target.with_name(target.name + suffix)
                shutil.copyfile(source, copy)
                copied.append((copy, suffix))
        except OSError as exc:
            for copy, _suffix in copied:
                copy.unlink(missing_ok=True)
            raise BackupRejectedError(
                f"Mise de côté de la base actuelle impossible ({exc}) : rien n'a été restauré."
            ) from exc
        return copied

    def _set_aside(self, set_aside: Path) -> None:
        """Copie cohérente ; à défaut (base corrompue), copie brute avec ``-wal``/``-shm``.

        La copie brute est faite d'abord : SQLite peut effacer un ``-wal`` qu'il ne sait pas
        lire pendant la tentative de copie cohérente.
        """
        raw = self._raw_copy(set_aside.with_name(set_aside.name + ".raw"))
        try:
            consistent_copy(self._path, set_aside)
        except (OSError, sqlite3.Error):
            try:
                for copy, suffix in raw:
                    copy.replace(set_aside.with_name(set_aside.name + suffix))
            except OSError as exc:
                raise BackupRejectedError(
                    f"Mise de côté de la base actuelle impossible ({exc}) : rien n'a été restauré."
                ) from exc
            return
        for copy, _suffix in raw:
            copy.unlink(missing_ok=True)

    def install(self, candidate: Path, stamp: str) -> Path | None:
        set_aside: Path | None = None
        if self._path.is_file():
            set_aside = self._set_aside_path(stamp)
            self._set_aside(set_aside)
        # Copie sur le même volume puis renommage atomique ; la source n'est jamais déplacée.
        incoming = self._path.with_name(self._path.name + ".restoring")
        try:
            shutil.copyfile(candidate, incoming)
            _fsync(incoming)
            # Un -wal resté là serait rejoué sur la base restaurée : il disparaît d'abord
            # (son contenu est dans la copie mise de côté).
            for suffix in ("-wal", "-shm"):
                self._path.with_name(self._path.name + suffix).unlink(missing_ok=True)
            incoming.replace(self._path)
        except BaseException:
            incoming.unlink(missing_ok=True)
            raise
        return set_aside
