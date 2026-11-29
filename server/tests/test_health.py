from __future__ import annotations

from collections.abc import Mapping

from fastapi.testclient import TestClient


def test_health_renvoie_ok(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def _entetes_cors(headers: Mapping[str, str]) -> list[str]:
    return [nom for nom in headers if nom.lower().startswith("access-control-")]


def test_health_sans_cors_meme_avec_origin(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})

    assert response.status_code == 200
    assert _entetes_cors(response.headers) == []


def test_preflight_sans_cors(client: TestClient) -> None:
    response = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert _entetes_cors(response.headers) == []
