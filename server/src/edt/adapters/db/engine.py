"""Moteur SQLite (WAL, clés étrangères) et application des migrations."""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from alembic.script.revision import RevisionError
from alembic.util import CommandError
from sqlalchemy import Engine, create_engine, event, inspect
from sqlalchemy.orm import Session, sessionmaker

from edt.adapters.db.backup import backup_before_migration

# Données du paquet : trouvées que le paquet soit installé ou lancé depuis les sources.
MIGRATIONS_DIR = Path(str(files("edt.adapters.db").joinpath("migrations")))


def _set_sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
    finally:
        cursor.close()


def create_sqlite_engine(database_path: Path) -> Engine:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", _set_sqlite_pragmas)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


def alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", MIGRATIONS_DIR.as_posix())
    return config


class DatabaseNewerThanCodeError(RuntimeError):
    """La base est à une révision inconnue du code (retour à une image plus ancienne)."""


def _check_revision_known(scripts: ScriptDirectory, current: str | None) -> None:
    if current is None:
        return
    try:
        known = scripts.get_revision(current) is not None
    except (RevisionError, CommandError):
        known = False
    if not known:
        raise DatabaseNewerThanCodeError(
            f"Base plus récente que le code (révision {current} inconnue de cette version). "
            "Revenir à la version qui l'a migrée, ou restaurer une sauvegarde antérieure "
            "à cette migration. Aucune copie ni migration n'a été faite."
        )


def _database_path(engine: Engine) -> Path | None:
    database = engine.url.database
    if not database or database == ":memory:":
        return None
    return Path(database)


def upgrade_database(engine: Engine) -> None:
    """Applique toutes les migrations commitées (jamais de retour arrière).

    Si la base existe et n'est pas à ``head``, une copie cohérente est faite d'abord ;
    si elle échoue, :class:`~edt.adapters.db.backup.MigrationBackupError` est levée
    et aucune migration n'a lieu. Une base à une révision inconnue du code lève
    :class:`DatabaseNewerThanCodeError`, sans copie (sinon chaque redémarrage
    ajouterait une copie et évincerait les vraies sauvegardes).
    """
    config = alembic_config()
    scripts = ScriptDirectory.from_config(config)
    head = scripts.get_current_head()
    database_path = _database_path(engine)
    if database_path is not None and database_path.is_file():
        with engine.connect() as connection:
            current = MigrationContext.configure(connection).get_current_revision()
            # Base neuve (aucune table) : rien à protéger.
            has_data = current is not None or bool(inspect(connection).get_table_names())
        _check_revision_known(scripts, current)
        if current != head and has_data:
            backup_before_migration(database_path, current)
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
