"""Sauvegarde de la base avant toute migration au démarrage (serveur et CLI)."""

from __future__ import annotations

import io
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from edt.adapters.db import engine as engine_module
from edt.adapters.db.backup import (
    MigrationBackupError,
    backup_before_migration,
    list_backups,
)
from edt.adapters.db.engine import (
    MIGRATIONS_DIR,
    DatabaseNewerThanCodeError,
    create_sqlite_engine,
    upgrade_database,
)
from edt.cli import main
from edt.config import Settings
from edt.web.app import create_app
from tests.conftest import BASE_URL, PASSWORD, execute, query

MIGRATION_ESSAI = '''"""Table de test

Revision ID: 9999
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "9999"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("essai", sa.Column("id", sa.Integer(), primary_key=True))


def downgrade() -> None:
    raise NotImplementedError
'''

RESET = ["create-account", "--reset", "--username", "julien", "--password-stdin"]


def _upgrade(path: Path) -> None:
    engine = create_sqlite_engine(path)
    try:
        upgrade_database(engine)
    finally:
        engine.dispose()


def _revision(path: Path) -> str:
    return query(path, "SELECT version_num FROM alembic_version")[0][0]


def _tables(path: Path) -> set[str]:
    return {row[0] for row in query(path, "SELECT name FROM sqlite_master WHERE type='table'")}


@pytest.fixture
def base_a_jour(database_path: Path) -> Path:
    """Base migrée avec les migrations réelles, contenant une donnée."""
    _upgrade(database_path)
    execute(
        database_path,
        "INSERT INTO account (username, password_hash, created_at) VALUES (?, ?, ?)",
        ("julien", "$argon2id$factice", "2026-11-30 00:00:00"),
    )
    return database_path


@pytest.fixture
def migration_due(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Les migrations réelles plus une 9999 : une base à jour (0002) n'est plus à head."""
    scripts = tmp_path / "migrations"
    shutil.copytree(MIGRATIONS_DIR, scripts, ignore=shutil.ignore_patterns("__pycache__"))
    (scripts / "versions" / "9999_essai.py").write_text(MIGRATION_ESSAI, encoding="utf-8")
    monkeypatch.setattr(engine_module, "MIGRATIONS_DIR", scripts)
    return scripts


def _bloquer_les_copies(database_path: Path) -> None:
    (database_path.parent / "backups").write_text("pas un dossier", encoding="utf-8")


def test_migrations_embarquees_dans_le_paquet() -> None:
    assert MIGRATIONS_DIR.name == "migrations"
    assert MIGRATIONS_DIR.parent.name == "db"
    assert (MIGRATIONS_DIR / "env.py").is_file()
    assert (MIGRATIONS_DIR / "script.py.mako").is_file()


def test_migration_due_copie_puis_migre(base_a_jour: Path, migration_due: Path) -> None:
    _upgrade(base_a_jour)

    copies = list_backups(base_a_jour)
    assert len(copies) == 1
    copie = copies[0]
    assert copie.parent == base_a_jour.parent / "backups"
    assert copie.name.startswith("pre-migration-0002-")
    assert copie.name.endswith("Z.sqlite")
    # La copie est cohérente et à l'ancienne révision ; la base est migrée.
    assert _revision(copie) == "0002"
    assert query(copie, "SELECT username FROM account") == [("julien",)]
    assert "essai" not in _tables(copie)
    assert _revision(base_a_jour) == "9999"
    assert "essai" in _tables(base_a_jour)


def test_base_a_jour_aucune_copie(base_a_jour: Path) -> None:
    _upgrade(base_a_jour)

    assert list_backups(base_a_jour) == []
    assert not (base_a_jour.parent / "backups").exists()


def test_base_neuve_aucune_copie(database_path: Path, migration_due: Path) -> None:
    _upgrade(database_path)

    assert _revision(database_path) == "9999"
    assert list_backups(database_path) == []


def test_retention_des_dix_plus_recentes(base_a_jour: Path) -> None:
    debut = datetime(2026, 11, 30, 8, 0, tzinfo=UTC)
    creees = [
        backup_before_migration(base_a_jour, "0001", now=debut + timedelta(minutes=i))
        for i in range(11)
    ]

    restantes = list_backups(base_a_jour)
    assert len(restantes) == 10
    assert creees[0] not in restantes
    assert not creees[0].exists()
    assert restantes == creees[1:]


def test_copie_impossible_la_migration_n_a_pas_lieu(
    base_a_jour: Path, migration_due: Path
) -> None:
    _bloquer_les_copies(base_a_jour)
    avant = base_a_jour.read_bytes()

    with pytest.raises(MigrationBackupError, match="Migration annulée"):
        _upgrade(base_a_jour)

    assert _revision(base_a_jour) == "0002"
    assert "essai" not in _tables(base_a_jour)
    assert base_a_jour.read_bytes() == avant


def test_copie_impossible_le_serveur_ne_demarre_pas(
    base_a_jour: Path, migration_due: Path
) -> None:
    _bloquer_les_copies(base_a_jour)
    application = create_app(Settings(database_path=base_a_jour))

    with pytest.raises(MigrationBackupError):
        with TestClient(application, base_url=BASE_URL):
            pass

    assert _revision(base_a_jour) == "0002"


def test_demarrage_du_serveur_sauvegarde_avant_migration(
    base_a_jour: Path, migration_due: Path
) -> None:
    application = create_app(Settings(database_path=base_a_jour))
    with TestClient(application, base_url=BASE_URL):
        pass

    assert len(list_backups(base_a_jour)) == 1
    assert _revision(base_a_jour) == "9999"


def test_la_cli_sauvegarde_avant_migration(
    base_a_jour: Path, migration_due: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{PASSWORD}\n"))

    assert main(RESET) == 0

    assert len(list_backups(base_a_jour)) == 1
    assert _revision(base_a_jour) == "9999"


def test_la_cli_s_arrete_si_la_copie_echoue(
    base_a_jour: Path,
    migration_due: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _bloquer_les_copies(base_a_jour)
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{PASSWORD}\n"))

    assert main(RESET) == 1

    assert "Migration annulée" in capsys.readouterr().err
    assert _revision(base_a_jour) == "0002"


def test_base_a_une_revision_inconnue_aucune_copie(base_a_jour: Path) -> None:
    execute(base_a_jour, "UPDATE alembic_version SET version_num = 'ffff'")

    with pytest.raises(DatabaseNewerThanCodeError, match="Base plus récente que le code"):
        _upgrade(base_a_jour)

    assert not (base_a_jour.parent / "backups").exists()
    assert _revision(base_a_jour) == "ffff"


def test_revision_inconnue_le_serveur_ne_demarre_pas(base_a_jour: Path) -> None:
    execute(base_a_jour, "UPDATE alembic_version SET version_num = 'ffff'")
    application = create_app(Settings(database_path=base_a_jour))

    with pytest.raises(DatabaseNewerThanCodeError):
        with TestClient(application, base_url=BASE_URL):
            pass

    assert list_backups(base_a_jour) == []


def test_revision_inconnue_la_cli_s_arrete(
    base_a_jour: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    execute(base_a_jour, "UPDATE alembic_version SET version_num = 'ffff'")
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{PASSWORD}\n"))

    assert main(RESET) == 1

    assert "Base plus récente que le code" in capsys.readouterr().err
    assert list_backups(base_a_jour) == []


def test_retention_garde_la_derniere_copie_de_chaque_revision(base_a_jour: Path) -> None:
    debut = datetime(2026, 11, 30, 8, 0, tzinfo=UTC)
    copie_a = backup_before_migration(base_a_jour, "000a", now=debut)
    copies_b = [
        backup_before_migration(base_a_jour, "000b", now=debut + timedelta(minutes=i + 1))
        for i in range(11)
    ]

    restantes = list_backups(base_a_jour)
    assert len(restantes) == 10
    assert copie_a in restantes
    assert restantes == [copie_a, *copies_b[2:]]
