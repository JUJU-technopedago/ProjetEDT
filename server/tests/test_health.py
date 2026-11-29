from __future__ import annotations

from collections.abc import Mapping

from fastapi.testclient import TestClient


def test_health_renvoie_ok_avec_une_session(auth_client: TestClient) -> None:
    response = auth_client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_sans_cookie_renvoie_401(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 401
    assert response.json() == {"code": "NON_AUTHENTIFIE", "params": {}, "details": []}


def _entetes_cors(headers: Mapping[str, str]) -> list[str]:
    return [nom for nom in headers if nom.lower().startswith("access-control-")]


def test_health_sans_cors_meme_avec_origin(auth_client: TestClient) -> None:
    response = auth_client.get("/api/health", headers={"Origin": "http://localhost:5173"})

    assert response.status_code == 200
    assert _entetes_cors(response.headers) == []


def test_preflight_sans_cors(auth_client: TestClient) -> None:
    response = auth_client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert _entetes_cors(response.headers) == []
