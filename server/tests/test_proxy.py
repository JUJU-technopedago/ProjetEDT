"""Derrière Caddy : uvicorn --proxy-headers --forwarded-allow-ips='*'.

Le middleware d'uvicorn est appliqué comme en production ; Caddy réécrit
X-Forwarded-For et conserve Host.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from tests.conftest import PASSWORD

DOMAINE = "edt.exemple.fr"
CADDY = ("172.18.0.2", 50000)


@pytest.fixture
def derriere_caddy(app: FastAPI, client: TestClient, account: str) -> Iterator[TestClient]:
    proxied = ProxyHeadersMiddleware(app, trusted_hosts="*")
    with TestClient(proxied, base_url=f"https://{DOMAINE}", client=CADDY) as c:
        yield c


def _login(c: TestClient, ip: str, password: str = PASSWORD, origin: str | None = None):
    headers = {"X-Forwarded-For": ip, "X-Forwarded-Proto": "https"}
    if origin is not None:
        headers["Origin"] = origin
    return c.post(
        "/api/auth/login", json={"username": "julien", "password": password}, headers=headers
    )


def test_le_blocage_porte_sur_l_adresse_reelle_du_client(derriere_caddy: TestClient) -> None:
    for _ in range(5):
        assert _login(derriere_caddy, "203.0.113.7", "mauvais-mot-de-passe").status_code == 401

    assert _login(derriere_caddy, "203.0.113.7").status_code == 429
    # Même adresse TCP (Caddy), autre client : pas bloqué.
    assert _login(derriere_caddy, "198.51.100.9").status_code == 204


def test_origine_du_domaine_acceptee_host_conserve(derriere_caddy: TestClient) -> None:
    response = _login(derriere_caddy, "203.0.113.7", origin=f"https://{DOMAINE}")

    assert response.status_code == 204


def test_autre_origine_refusee(derriere_caddy: TestClient) -> None:
    response = _login(derriere_caddy, "203.0.113.7", origin="https://evil.example")

    assert response.status_code == 403
    assert response.json()["code"] == "ORIGINE_REFUSEE"
