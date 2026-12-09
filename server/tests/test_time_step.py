"""Story 2.9 : pas de saisie des horaires (30 min ou 1 h).

Une ligne de la matrice par test, colonne exacte de la migration 0009, règles du domaine et
isolation par établissement."""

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
from edt.domain.establishment import EstablishmentRuleError, TIME_STEPS, validate_settings
from tests.conftest import execute, query
from tests.test_rooms import _cli, lyon  # noqa: F401  (fixture)
from tests.test_teachers import (  # noqa: F401  (fixture)
    PAUL,
    SOPHIE,
    _ajouter,
    deux_etablissements,
)
from tests.test_unavailability import _plage, _saisir

REGLAGES = {
    "name": "Alliance de Lyon",
    "country_code": "FR",
    "holiday_zone": "metropole",
    "overtime_threshold_pct": 0,
    "date_input_format": "DD/MM/YYYY",
}


def _regler(client: TestClient, pas: Any, eid: int = 1) -> httpx.Response:
    return client.put(
        f"/api/establishments/{eid}/settings", json={**REGLAGES, "time_step_minutes": pas}
    )


def _pas_en_base(database_path: Path, eid: int = 1) -> int:
    return query(
        database_path, "SELECT time_step_minutes FROM establishment WHERE id = ?", (eid,)
    )[0][0]


# --- Domaine ---------------------------------------------------------------------------


def test_pas_permis() -> None:
    assert TIME_STEPS == (30, 60)
    reglages = validate_settings(
        "A", "DE", None, 0, {"DE"}, time_step_minutes=60, date_input_format="DD/MM/YYYY"
    )
    assert reglages.time_step_minutes == 60
    reglages = validate_settings(
        "A", "DE", None, 0, {"DE"}, time_step_minutes=30, date_input_format="DD/MM/YYYY"
    )
    assert reglages.time_step_minutes == 30
    with pytest.raises(TypeError):
        validate_settings("A", "DE", None, 0, {"DE"})  # type: ignore[call-arg]


@pytest.mark.parametrize("pas", [45, 15, 0, None, True, "60", 60.0, 120])
def test_pas_refuse_par_le_domaine(pas: object) -> None:
    with pytest.raises(EstablishmentRuleError) as exc:
        validate_settings(
            "A", "DE", None, 0, {"DE"}, time_step_minutes=pas, date_input_format="DD/MM/YYYY"
        )
    assert exc.value.code is Code.PAS_HORAIRE_INVALIDE


# --- Migration 0009 --------------------------------------------------------------------


def test_defaut_apres_migration(database_path: Path) -> None:
    """Établissement existant avant 0009 : passe à 30, rien ne change pour lui."""
    engine = create_sqlite_engine(database_path)
    try:
        config = alembic_config()
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "0008")
        execute(
            database_path,
            "INSERT INTO establishment (name, created_at, updated_at) "
            "VALUES ('Lyon', '2026-12-01 10:00:00', '2026-12-01 10:00:00')",
        )
        upgrade_database(engine)
    finally:
        engine.dispose()

    assert query(database_path, "SELECT name, time_step_minutes FROM establishment") == [
        ("Lyon", 30)
    ]


def test_colonne_exacte(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    colonne = next(
        ligne
        for ligne in query(database_path, "PRAGMA table_info(establishment)")
        if ligne[1] == "time_step_minutes"
    )
    # (cid, name, type, notnull, dflt_value, pk)
    assert colonne[2:] == ("INTEGER", 1, "'30'", 0)
    with pytest.raises(sqlite3.IntegrityError):
        execute(database_path, "UPDATE establishment SET time_step_minutes = 45")


def test_etablissement_neuf_a_30(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    assert lyon.get("/api/establishments/1/settings").json()["time_step_minutes"] == 30
    assert _pas_en_base(database_path) == 30


# --- Matrice ---------------------------------------------------------------------------


def test_passer_a_une_heure(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    sophie = _ajouter(lyon, SOPHIE)
    assert _saisir(lyon, sophie["id"], [_plage(2, 540, 660)]).status_code == 200

    response = _regler(lyon, 60)

    assert response.status_code == 200, response.text
    assert response.json()["time_step_minutes"] == 60
    assert lyon.get("/api/establishments/1/settings").json()["time_step_minutes"] == 60
    assert _pas_en_base(database_path) == 60


@pytest.mark.parametrize("pas", [45, 0, 15, None, True, "60"])
def test_valeur_interdite(lyon: TestClient, database_path: Path, pas: Any) -> None:  # noqa: F811
    response = _regler(lyon, pas)

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "PAS_HORAIRE_INVALIDE"
    assert _pas_en_base(database_path) == 30


def test_pas_requis(lyon: TestClient) -> None:  # noqa: F811
    response = lyon.put("/api/establishments/1/settings", json=REGLAGES)
    assert response.status_code == 422
    assert response.json()["code"] == "REQUETE_INVALIDE"


def test_passage_refuse_archives_compris(
    lyon: TestClient,  # noqa: F811
    database_path: Path,
) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    paul = _ajouter(lyon, PAUL)
    _ajouter(lyon, {**PAUL, "first_name": "Léa"})  # sans plage : non compté
    for prof in (sophie, paul):
        assert _saisir(lyon, prof["id"], [_plage(3, 570, 660)]).status_code == 200
    # Plusieurs plages à la demi-heure : Sophie ne compte qu'une fois.
    plages = [_plage(3, 570, 660), _plage(4, 450, 480), _plage(5, 600, 630)]
    assert _saisir(lyon, sophie["id"], plages).status_code == 200
    assert lyon.post(f"/api/establishments/1/teachers/{paul['id']}/archive").status_code == 200
    avant = query(database_path, "SELECT * FROM establishment")

    response = _regler(lyon, 60)

    assert response.status_code == 409, response.text
    assert response.json() == {
        "code": "PAS_HORAIRE_INCOMPATIBLE",
        "params": {"count": 2},
        "details": [],
    }
    assert query(database_path, "SELECT * FROM establishment") == avant


def test_plage_non_alignee(lyon: TestClient) -> None:  # noqa: F811
    sophie = _ajouter(lyon, SOPHIE)
    assert _regler(lyon, 60).status_code == 200

    response = _saisir(lyon, sophie["id"], [_plage(2, 540, 630)])

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "INDISPONIBILITE_INVALIDE"
    assert response.json()["params"] == {"field": "end_minute", "index": 0, "step_minutes": 60}
    # Sur l'heure : accepté.
    assert _saisir(lyon, sophie["id"], [_plage(2, 540, 660)]).status_code == 200


def test_retour_a_30_toujours_permis(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    sophie = _ajouter(lyon, SOPHIE)
    assert _regler(lyon, 60).status_code == 200
    assert _saisir(lyon, sophie["id"], [_plage(2, 540, 660)]).status_code == 200

    response = _regler(lyon, 30)

    assert response.status_code == 200, response.text
    assert _pas_en_base(database_path) == 30
    assert _saisir(lyon, sophie["id"], [_plage(2, 540, 630)]).status_code == 200


def test_enregistrer_sans_changer_le_pas_ne_verifie_pas_les_plages(
    lyon: TestClient,  # noqa: F811
    database_path: Path,
) -> None:
    """Déjà à 1 h, une plage à la demi-heure (insérée en base) ne bloque pas un renommage."""
    sophie = _ajouter(lyon, SOPHIE)
    assert _regler(lyon, 60).status_code == 200
    execute(
        database_path,
        "INSERT INTO weekly_unavailability "
        "(establishment_id, teacher_id, weekday, start_minute, end_minute) "
        f"VALUES (1, {sophie['id']}, 2, 570, 600)",
    )

    response = lyon.put(
        "/api/establishments/1/settings",
        json={**REGLAGES, "name": "Alliance de Lyon-Centre", "time_step_minutes": 60},
    )

    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Alliance de Lyon-Centre"


# --- Isolation -------------------------------------------------------------------------


def test_isolation(
    deux_etablissements: tuple[TestClient, TestClient],  # noqa: F811
    database_path: Path,
) -> None:
    """Les plages de Nice ne bloquent pas Lyon ; le pas de Lyon ne s'applique pas à Nice."""
    julien, marie = deux_etablissements
    # Nadia (id 2, Nice) a une plage à la demi-heure.
    assert _saisir(marie, 2, [_plage(1, 570, 600)], eid=2).status_code == 200

    assert _regler(julien, 60, eid=1).status_code == 200
    assert _pas_en_base(database_path, 1) == 60
    assert _pas_en_base(database_path, 2) == 30
    # Nice reste à 30 : la demi-heure y est toujours acceptée.
    assert _saisir(marie, 2, [_plage(1, 570, 630)], eid=2).status_code == 200
    # Lyon ne voit pas Nice.
    response = _regler(julien, 60, eid=2)
    assert response.status_code == 404
    assert response.json()["code"] == "ETABLISSEMENT_INTROUVABLE"
