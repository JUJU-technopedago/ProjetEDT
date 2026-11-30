"""Journaux JSON sur stdout et journal d'accès maison."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from edt.config import Settings
from edt.logging_config import JsonFormatter, StdoutHandler, configure_logging
from edt.web.app import create_app
from tests.conftest import BASE_URL, PASSWORD, USERNAME


def _lignes(sortie: str) -> list[dict]:
    return [json.loads(ligne) for ligne in sortie.splitlines() if ligne.strip()]


def _acces(sortie: str) -> list[dict]:
    return [ligne for ligne in _lignes(sortie) if ligne["logger"] == "edt.access"]


def test_format_json_une_ligne_avec_champs() -> None:
    record = logging.LogRecord("edt.test", logging.WARNING, __file__, 1, "évènement %s", ("x",), None)
    record.champ = 42

    ligne = JsonFormatter().format(record)

    assert "\n" not in ligne
    donnees = json.loads(ligne)
    assert donnees["level"] == "warning"
    assert donnees["logger"] == "edt.test"
    assert donnees["event"] == "évènement x"
    assert donnees["champ"] == 42
    assert donnees["ts"].endswith("Z")


def test_exception_sur_une_seule_ligne() -> None:
    try:
        raise RuntimeError("panne\nsur deux lignes")
    except RuntimeError:
        import sys

        record = logging.LogRecord(
            "edt", logging.ERROR, __file__, 1, "erreur", None, sys.exc_info()
        )

    ligne = JsonFormatter().format(record)

    assert "\n" not in ligne
    assert "RuntimeError" in json.loads(ligne)["exc"]


def test_configuration_idempotente() -> None:
    configure_logging()
    configure_logging()

    racine = logging.getLogger().handlers
    assert sum(isinstance(h, StdoutHandler) for h in racine) == 1
    assert logging.getLogger("uvicorn.access").disabled


def test_une_ligne_json_par_requete_sans_chaine_de_requete_ni_cookie(
    client: TestClient, account: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    response = client.post(
        "/api/auth/login?jeton=secret-de-requete",
        json={"username": USERNAME, "password": PASSWORD},
    )
    assert response.status_code == 204
    client.get("/api/health?q=secret-de-requete")

    # Les lignes du client de test (httpx) ne sont pas celles du serveur.
    sortie = "\n".join(
        ligne
        for ligne in capsys.readouterr().out.splitlines()
        if json.loads(ligne)["logger"] != "httpx"
    )
    acces = _acces(sortie)
    assert [(l["method"], l["path"], l["status"]) for l in acces] == [
        ("POST", "/api/auth/login", 204),
        ("GET", "/api/health", 200),
    ]
    for ligne in acces:
        assert ligne["level"] == "info"
        assert isinstance(ligne["duration_ms"], (int, float))
        assert set(ligne) == {"ts", "level", "logger", "event", "method", "path", "status", "duration_ms"}
    assert "secret-de-requete" not in sortie
    assert USERNAME not in sortie
    assert PASSWORD not in sortie
    cookie = client.cookies.get("__Host-edt_session")
    assert cookie and cookie not in sortie
    # Toutes les lignes émises sont du JSON.
    assert all(isinstance(l, dict) for l in _lignes(sortie))


def test_exception_ligne_error_json(
    database_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    application = create_app(Settings(database_path=database_path))
    router = APIRouter(prefix="/api")

    @router.get("/panne")
    def panne() -> None:
        raise RuntimeError("panne simulée")

    application.include_router(router)
    with TestClient(application, base_url=BASE_URL, raise_server_exceptions=False) as c:
        capsys.readouterr()
        assert c.get("/api/panne").status_code == 500

    lignes = _lignes(capsys.readouterr().out)
    erreurs = [l for l in lignes if l["level"] == "error"]
    assert any("RuntimeError" in l.get("exc", "") for l in erreurs)
    assert any(l["logger"] == "edt.access" and l["status"] == 500 for l in erreurs)


def _app_de_test(handler):  # noqa: ANN001, ANN202
    from edt.web.access_log import AccessLogMiddleware

    return AccessLogMiddleware(handler)


def _executer(app, caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:  # noqa: ANN001
    import asyncio

    scope = {"type": "http", "method": "GET", "path": "/x"}

    async def receive():  # noqa: ANN202
        return {"type": "http.request"}

    async def send(_message) -> None:  # noqa: ANN001
        return None

    with caplog.at_level(logging.INFO, logger="edt.access"):
        try:
            asyncio.run(app(scope, receive, send))
        except BaseException:  # noqa: BLE001
            pass
    return [r for r in caplog.records if r.name == "edt.access"]


def test_exception_apres_debut_de_reponse_garde_le_vrai_statut(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def handler(scope, receive, send) -> None:  # noqa: ANN001
        await send({"type": "http.response.start", "status": 200, "headers": []})
        raise RuntimeError("après le début")

    (record,) = _executer(_app_de_test(handler), caplog)

    assert record.status == 200
    assert record.levelno == logging.INFO


def test_client_parti_avant_la_reponse_499_info(caplog: pytest.LogCaptureFixture) -> None:
    import asyncio

    async def handler(scope, receive, send) -> None:  # noqa: ANN001
        raise asyncio.CancelledError

    (record,) = _executer(_app_de_test(handler), caplog)

    assert record.status == 499
    assert record.levelno == logging.INFO


def test_exception_avant_la_reponse_500_error(caplog: pytest.LogCaptureFixture) -> None:
    async def handler(scope, receive, send) -> None:  # noqa: ANN001
        raise RuntimeError("panne")

    (record,) = _executer(_app_de_test(handler), caplog)

    assert record.status == 500
    assert record.levelno == logging.ERROR


def test_chemin_de_la_base_journalise_au_demarrage(
    database_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with TestClient(create_app(Settings(database_path=database_path)), base_url=BASE_URL):
        pass

    lignes = [l for l in _lignes(capsys.readouterr().out) if l["event"] == "base de donnees"]
    assert len(lignes) == 1
    assert lignes[0]["database_path"] == str(database_path)
