"""Service de la SPA compilée (EDT_SPA_DIR) et cohabitation avec /api."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from edt.config import Settings
from edt.web.app import create_app
from tests.conftest import BASE_URL

INDEX = "<!doctype html><title>EDT</title><div id=root></div>"
SCRIPT = "console.log('edt')"


@pytest.fixture
def spa_dir(tmp_path: Path) -> Path:
    folder = tmp_path / "spa"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text(INDEX, encoding="utf-8")
    (folder / "assets" / "index-x.js").write_text(SCRIPT, encoding="utf-8")
    (folder / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    return folder


@pytest.fixture
def spa_client(database_path: Path, spa_dir: Path) -> Iterator[TestClient]:
    application = create_app(Settings(database_path=database_path, spa_dir=spa_dir))
    with TestClient(application, base_url=BASE_URL) as client:
        yield client


def _csp(response) -> str:  # noqa: ANN001
    return response.headers.get("content-security-policy", "")


def test_racine_sert_index_html_sans_cache_avec_csp(spa_client: TestClient) -> None:
    response = spa_client.get("/")

    assert response.status_code == 200
    assert response.text == INDEX
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"
    assert "default-src 'self'" in _csp(response)
    assert "frame-ancestors 'none'" in _csp(response)


@pytest.mark.parametrize("chemin", ["/etablissement", "/mois/2026-09", "/connexion?suivant=/x"])
def test_route_spa_profonde_renvoie_index_html(spa_client: TestClient, chemin: str) -> None:
    response = spa_client.get(chemin)

    assert response.status_code == 200
    assert response.text == INDEX
    assert response.headers["cache-control"] == "no-cache"


def test_fichier_compile_servi_immutable(spa_client: TestClient) -> None:
    response = spa_client.get("/assets/index-x.js")

    assert response.status_code == 200
    assert response.text == SCRIPT
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_fichier_compile_absent_renvoie_404(spa_client: TestClient) -> None:
    response = spa_client.get("/assets/absent-y.js")

    assert response.status_code == 404
    assert response.json()["code"] == "RESSOURCE_INTROUVABLE"


def test_autre_fichier_de_la_racine_servi(spa_client: TestClient) -> None:
    response = spa_client.get("/favicon.svg")

    assert response.status_code == 200
    assert response.text == "<svg/>"


@pytest.mark.parametrize("methode", ["GET", "POST", "DELETE"])
@pytest.mark.parametrize("chemin", ["/api", "/api/inconnu", "/api/inconnu/profond"])
def test_api_inconnue_renvoie_404_json_jamais_index(
    spa_client: TestClient, methode: str, chemin: str
) -> None:
    response = spa_client.request(methode, chemin, headers={"Origin": BASE_URL})

    assert response.status_code == 404
    assert response.json() == {"code": "RESSOURCE_INTROUVABLE", "params": {}, "details": []}
    assert response.headers["cache-control"] == "no-store"


def test_api_inchangee_avec_la_spa(spa_client: TestClient) -> None:
    response = spa_client.get("/api/health")

    assert response.status_code == 401
    assert response.json()["code"] == "NON_AUTHENTIFIE"


def test_pas_de_traversee_de_dossier(spa_client: TestClient, spa_dir: Path) -> None:
    (spa_dir.parent / "secret.txt").write_text("secret", encoding="utf-8")

    for chemin in ("/..%2Fsecret.txt", "/assets/..%2F..%2Fsecret.txt"):
        assert "secret" not in spa_client.get(chemin).text


def test_sans_spa_la_racine_renvoie_404(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 404
    assert response.json()["code"] == "RESSOURCE_INTROUVABLE"
    assert client.get("/etablissement").status_code == 404
    assert client.get("/api/health").status_code == 401


def test_spa_sans_index_refusee(database_path: Path, tmp_path: Path) -> None:
    vide = tmp_path / "vide"
    vide.mkdir()

    with pytest.raises(RuntimeError, match="index.html"):
        create_app(Settings(database_path=database_path, spa_dir=vide))
