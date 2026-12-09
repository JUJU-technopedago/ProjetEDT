"""Story 2.11 : format de saisie des dates (JJ/MM/AAAA ou AAAA/MM/JJ).

Une ligne de la matrice par test côté serveur (défaut, valeur interdite), colonne exacte de
la migration 0011, règles du domaine et isolation par établissement. Le serveur ne fait que
stocker le réglage : il reçoit et renvoie toujours des dates ISO."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic import command
from fastapi.testclient import TestClient

from edt.adapters.db.engine import alembic_config, create_sqlite_engine, upgrade_database
from edt.domain.codes import Code
from edt.domain.establishment import (
    DATE_INPUT_FORMATS,
    DEFAULT_DATE_INPUT_FORMAT,
    EstablishmentRuleError,
    validate_settings,
)
from tests.conftest import execute, query
from tests.test_rooms import lyon  # noqa: F401  (fixture)
from tests.test_teachers import deux_etablissements  # noqa: F401  (fixture)
from tests.test_time_step import REGLAGES


def _regler(client: TestClient, format_: Any, eid: int = 1) -> httpx.Response:
    return client.put(
        f"/api/establishments/{eid}/settings",
        json={**REGLAGES, "time_step_minutes": 30, "date_input_format": format_},
    )


def _format_en_base(database_path: Path, eid: int = 1) -> str:
    return query(
        database_path, "SELECT date_input_format FROM establishment WHERE id = ?", (eid,)
    )[0][0]


# --- Domaine ---------------------------------------------------------------------------


def _valider(format_: object) -> str:
    return validate_settings(
        "A", "DE", None, 0, {"DE"}, time_step_minutes=30, date_input_format=format_
    ).date_input_format


def test_formats_permis() -> None:
    assert DATE_INPUT_FORMATS == ("DD/MM/YYYY", "YYYY/MM/DD")
    assert DEFAULT_DATE_INPUT_FORMAT == "DD/MM/YYYY"
    assert _valider("DD/MM/YYYY") == "DD/MM/YYYY"
    assert _valider("YYYY/MM/DD") == "YYYY/MM/DD"
    with pytest.raises(TypeError):
        validate_settings("A", "DE", None, 0, {"DE"}, time_step_minutes=30)  # type: ignore[call-arg]


@pytest.mark.parametrize(
    "format_",
    ["MM/DD/YYYY", "dd/mm/yyyy", " DD/MM/YYYY", "DD-MM-YYYY", "", None, 1, True, ["DD/MM/YYYY"]],
)
def test_format_refuse_par_le_domaine(format_: object) -> None:
    with pytest.raises(EstablishmentRuleError) as exc:
        _valider(format_)
    assert exc.value.code is Code.FORMAT_DATE_INVALIDE
    assert exc.value.params == {
        "field": "date_input_format",
        "allowed": ["DD/MM/YYYY", "YYYY/MM/DD"],
    }


# --- Migration 0011 --------------------------------------------------------------------


def test_defaut_apres_migration(database_path: Path) -> None:
    """Établissement existant avant 0011 : passe à JJ/MM/AAAA."""
    engine = create_sqlite_engine(database_path)
    try:
        config = alembic_config()
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "0010")
        execute(
            database_path,
            "INSERT INTO establishment (name, created_at, updated_at) "
            "VALUES ('Lyon', '2026-12-01 10:00:00', '2026-12-01 10:00:00')",
        )
        upgrade_database(engine)
    finally:
        engine.dispose()

    assert query(database_path, "SELECT name, date_input_format FROM establishment") == [
        ("Lyon", "DD/MM/YYYY")
    ]


def test_colonne_exacte(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    colonne = next(
        ligne
        for ligne in query(database_path, "PRAGMA table_info(establishment)")
        if ligne[1] == "date_input_format"
    )
    # (cid, name, type, notnull, dflt_value, pk)
    assert colonne[2:] == ("TEXT", 1, "'DD/MM/YYYY'", 0)
    contrainte = query(
        database_path, "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'establishment'"
    )[0][0]
    assert "ck_establishment_date_input_format_allowed" in contrainte
    with pytest.raises(sqlite3.IntegrityError):
        execute(database_path, "UPDATE establishment SET date_input_format = 'MM/DD/YYYY'")


def test_etablissement_neuf_en_jj_mm_aaaa(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    assert lyon.get("/api/establishments/1/settings").json()["date_input_format"] == "DD/MM/YYYY"
    assert _format_en_base(database_path) == "DD/MM/YYYY"


# --- Matrice ---------------------------------------------------------------------------


def test_passer_en_aaaa_mm_jj(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    response = _regler(lyon, "YYYY/MM/DD")

    assert response.status_code == 200, response.text
    assert response.json()["date_input_format"] == "YYYY/MM/DD"
    assert lyon.get("/api/establishments/1/settings").json()["date_input_format"] == "YYYY/MM/DD"
    assert _format_en_base(database_path) == "YYYY/MM/DD"
    # Et retour.
    assert _regler(lyon, "DD/MM/YYYY").status_code == 200
    assert _format_en_base(database_path) == "DD/MM/YYYY"


@pytest.mark.parametrize("format_", ["MM/DD/YYYY", "yyyy/mm/dd", "", None, 1, True])
def test_valeur_interdite(lyon: TestClient, database_path: Path, format_: Any) -> None:  # noqa: F811
    response = _regler(lyon, format_)

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "FORMAT_DATE_INVALIDE"
    assert response.json()["params"]["field"] == "date_input_format"
    assert _format_en_base(database_path) == "DD/MM/YYYY"


def test_format_requis(lyon: TestClient) -> None:  # noqa: F811
    corps = {**REGLAGES, "time_step_minutes": 30}
    corps.pop("date_input_format", None)
    response = lyon.put("/api/establishments/1/settings", json=corps)
    assert response.status_code == 422
    assert response.json()["code"] == "REQUETE_INVALIDE"


# --- Isolation -------------------------------------------------------------------------


def test_isolation(
    deux_etablissements: tuple[TestClient, TestClient],  # noqa: F811
    database_path: Path,
) -> None:
    julien, _marie = deux_etablissements

    assert _regler(julien, "YYYY/MM/DD", eid=1).status_code == 200
    assert _format_en_base(database_path, 1) == "YYYY/MM/DD"
    assert _format_en_base(database_path, 2) == "DD/MM/YYYY"
    # Lyon ne voit pas Nice.
    response = _regler(julien, "YYYY/MM/DD", eid=2)
    assert response.status_code == 404
    assert response.json()["code"] == "ETABLISSEMENT_INTROUVABLE"
    assert _format_en_base(database_path, 2) == "DD/MM/YYYY"
