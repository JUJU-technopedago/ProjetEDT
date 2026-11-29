"""Les migrations commitées produisent exactement le schéma des modèles."""

from __future__ import annotations

from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from edt.adapters.db.engine import create_sqlite_engine, upgrade_database
from edt.adapters.db.models import Base


def test_migrations_conformes_aux_modeles(tmp_path: Path) -> None:
    engine = create_sqlite_engine(tmp_path / "edt.sqlite")
    try:
        upgrade_database(engine)
        with engine.connect() as connection:
            differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    finally:
        engine.dispose()

    assert differences == []
