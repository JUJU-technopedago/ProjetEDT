from __future__ import annotations

from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel

from edt.web.app import create_app


class _Corps(BaseModel):
    nombre: int


def _app_avec_route_typee() -> TestClient:
    application = create_app()
    router = APIRouter(prefix="/api")

    @router.post("/essai")
    def essai(corps: _Corps) -> dict[str, int]:
        return {"nombre": corps.nombre}

    @router.get("/panne")
    def panne() -> None:
        raise RuntimeError("panne simulée")

    application.include_router(router)
    return TestClient(application, raise_server_exceptions=False)


def test_route_inconnue_renvoie_404_au_format_commun(client: TestClient) -> None:
    response = client.get("/api/inconnue")

    assert response.status_code == 404
    assert response.json() == {
        "code": "RESSOURCE_INTROUVABLE",
        "params": {},
        "details": [],
    }


def test_corps_invalide_renvoie_422_au_format_commun() -> None:
    response = _app_avec_route_typee().post("/api/essai", json={"nombre": "abc"})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "REQUETE_INVALIDE"
    assert body["params"] == {}
    assert isinstance(body["details"], list) and body["details"]
    assert body["details"][0]["loc"] == ["body", "nombre"]


def test_corps_valide_passe() -> None:
    response = _app_avec_route_typee().post("/api/essai", json={"nombre": 3})

    assert response.status_code == 200
    assert response.json() == {"nombre": 3}


def test_erreur_non_geree_renvoie_500_au_format_commun() -> None:
    response = _app_avec_route_typee().get("/api/panne")

    assert response.status_code == 500
    assert response.json() == {"code": "ERREUR_INTERNE", "params": {}, "details": []}


def test_methode_non_permise_reste_au_format_commun(client: TestClient) -> None:
    response = client.post("/api/health")

    assert response.status_code == 405
    assert response.json() == {"code": "REQUETE_INVALIDE", "params": {}, "details": []}
    assert "GET" in response.headers["allow"]
