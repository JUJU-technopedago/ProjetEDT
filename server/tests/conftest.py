from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from edt.application.auth import AuthService
from edt.config import Settings, get_settings
from edt.web.app import create_app

SERVER_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVER_ROOT.parent

USERNAME = "julien"
PASSWORD = "cheval-agrafe-correct-batterie"
# httpx ne renvoie un cookie ``Secure`` qu'à une URL https.
BASE_URL = "https://testserver"


@pytest.fixture
def database_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Base SQLite temporaire, propre à chaque test (aussi pour la CLI)."""
    path = tmp_path / "edt.sqlite"
    monkeypatch.setenv("EDT_DATABASE_PATH", str(path))
    get_settings.cache_clear()
    yield path
    get_settings.cache_clear()


@pytest.fixture
def app(database_path: Path) -> FastAPI:
    return create_app(Settings(database_path=database_path))


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, base_url=BASE_URL) as test_client:
        yield test_client


def auth_service(app: FastAPI) -> AuthService:
    return app.state.auth_service


@pytest.fixture
def account(app: FastAPI, client: TestClient) -> str:
    """Crée le compte unique (le client a démarré l'application et migré la base)."""
    auth_service(app).create_account(USERNAME, PASSWORD)
    return USERNAME


@pytest.fixture
def auth_client(client: TestClient, account: str) -> TestClient:
    response = client.post("/api/auth/login", json={"username": account, "password": PASSWORD})
    assert response.status_code == 204, response.text
    return client


def query(database_path: Path, sql: str, params: tuple = ()) -> list[tuple]:
    connection = sqlite3.connect(database_path)
    try:
        return connection.execute(sql, params).fetchall()
    finally:
        connection.close()


def execute(database_path: Path, sql: str, params: tuple = ()) -> None:
    connection = sqlite3.connect(database_path)
    try:
        connection.execute(sql, params)
        connection.commit()
    finally:
        connection.close()
