"""Matrice de la story 1.2, côté API."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from edt.config import Settings
from edt.web.app import create_app
from edt.web.auth import PUBLIC_ROUTES, SESSION_COOKIE
from tests.conftest import BASE_URL, PASSWORD, USERNAME, execute, query

LOGIN = "/api/auth/login"


def _login(client: TestClient, username: str = USERNAME, password: str = PASSWORD, **kwargs):
    return client.post(LOGIN, json={"username": username, "password": password}, **kwargs)


def _parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _set_cookie_header(response) -> str:
    cookies = [v for k, v in response.headers.multi_items() if k.lower() == "set-cookie"]
    assert len(cookies) == 1, cookies
    return cookies[0]


# --- Connexion valide -------------------------------------------------------


def test_connexion_valide_pose_le_cookie_de_session(client: TestClient, account: str) -> None:
    response = _login(client)

    assert response.status_code == 204
    cookie = _set_cookie_header(response)
    attributs = [part.strip().lower() for part in cookie.split(";")]
    assert attributs[0].startswith(f"{SESSION_COOKIE.lower()}=")
    assert not any(a.startswith("domain=") for a in attributs)
    assert "httponly" in attributs
    assert "secure" in attributs
    assert "samesite=strict" in attributs
    assert "path=/" in attributs
    assert client.cookies.get(SESSION_COOKIE)


def test_la_base_ne_contient_ni_mot_de_passe_ni_jeton_en_clair(
    auth_client: TestClient, database_path: Path
) -> None:
    token = auth_client.cookies[SESSION_COOKIE]
    contenu = database_path.read_bytes()
    for suffixe in ("-wal", "-shm"):
        fichier = database_path.with_name(database_path.name + suffixe)
        if fichier.exists():
            contenu += fichier.read_bytes()

    assert PASSWORD.encode() not in contenu
    assert token.encode() not in contenu
    (hash_stocke,) = query(database_path, "SELECT password_hash FROM account")[0]
    assert hash_stocke.startswith("$argon2id$")
    lignes = query(database_path, "SELECT token_hash FROM auth_session")
    assert lignes == [(hashlib.sha256(token.encode()).hexdigest(),)]


def test_session_renvoie_identifiant_et_echeance(auth_client: TestClient) -> None:
    response = auth_client.get("/api/auth/session")

    assert response.status_code == 200
    body = response.json()
    assert body["username"] == USERNAME
    assert body["expires_at"] == response.headers["X-Session-Expires-At"]
    echeance = _parse_utc(body["expires_at"])
    attendu = datetime.now(UTC) + timedelta(hours=8)
    assert abs((echeance - attendu).total_seconds()) < 60


# --- Identifiants faux ------------------------------------------------------


def test_identifiants_faux_meme_reponse_pour_identifiant_et_mot_de_passe(
    client: TestClient, account: str
) -> None:
    mauvais_mdp = _login(client, password="mauvais-mot-de-passe")
    mauvais_id = _login(client, username="inconnu")

    for response in (mauvais_mdp, mauvais_id):
        assert response.status_code == 401
        assert response.json() == {"code": "IDENTIFIANTS_INCORRECTS", "params": {}, "details": []}
        assert SESSION_COOKIE not in response.headers.get("set-cookie", "")
    assert client.cookies.get(SESSION_COOKIE) is None


# --- Force brute ------------------------------------------------------------


def test_sixieme_essai_apres_cinq_echecs_est_bloque_meme_avec_le_bon_mot_de_passe(
    client: TestClient, account: str, database_path: Path
) -> None:
    for _ in range(5):
        assert _login(client, password="mauvais-mot-de-passe").status_code == 401

    response = _login(client)

    assert response.status_code == 429
    assert response.json() == {
        "code": "TROP_DE_TENTATIVES",
        "params": {"wait_minutes": 15},
        "details": [],
    }
    assert response.headers["Retry-After"] == "900"
    assert query(database_path, "SELECT COUNT(*) FROM auth_session") == [(0,)]


# --- Sans session -----------------------------------------------------------


def _routes_api(app: FastAPI) -> list[tuple[str, str]]:
    # FastAPI 0.165 inclut les routeurs de façon paresseuse : le schéma OpenAPI
    # est la liste publique et complète des routes servies.
    routes = []
    for path, operations in app.openapi()["paths"].items():
        if path.startswith("/api/"):
            for method in operations:
                routes.append((method.upper(), path))
    return routes


def test_toute_route_api_hors_liste_blanche_exige_une_session(app: FastAPI, client: TestClient) -> None:
    routes = _routes_api(app)
    protegees = [r for r in routes if r not in PUBLIC_ROUTES]
    assert ("GET", "/api/health") in protegees
    assert ("POST", "/api/auth/logout") in protegees
    assert ("GET", "/api/auth/session") in protegees
    assert set(PUBLIC_ROUTES) <= set(routes)

    for method, path in protegees:
        response = client.request(method, path)
        assert response.status_code == 401, (method, path, response.text)
        assert response.json()["code"] == "NON_AUTHENTIFIE", (method, path)


def test_cookie_inconnu_renvoie_non_authentifie(client: TestClient) -> None:
    client.cookies.set(SESSION_COOKIE, "jeton-inconnu", domain="testserver")

    response = client.get("/api/auth/session")

    assert response.status_code == 401
    assert response.json()["code"] == "NON_AUTHENTIFIE"


# --- Session expirée --------------------------------------------------------


def test_session_expiree_renvoie_401_et_supprime_la_ligne(
    auth_client: TestClient, database_path: Path
) -> None:
    passe = (datetime.now(UTC) - timedelta(minutes=1)).replace(tzinfo=None)
    execute(database_path, "UPDATE auth_session SET expires_at = ?", (passe.isoformat(" "),))

    response = auth_client.get("/api/health")

    assert response.status_code == 401
    assert response.json() == {"code": "SESSION_EXPIREE", "params": {}, "details": []}
    assert "X-Session-Expires-At" not in response.headers
    assert query(database_path, "SELECT COUNT(*) FROM auth_session") == [(0,)]


# --- Glissement -------------------------------------------------------------


def test_requete_authentifiee_repousse_l_echeance(
    auth_client: TestClient, database_path: Path
) -> None:
    proche = (datetime.now(UTC) + timedelta(minutes=5)).replace(tzinfo=None, microsecond=0)
    execute(database_path, "UPDATE auth_session SET expires_at = ?", (proche.isoformat(" "),))

    response = auth_client.get("/api/health")

    assert response.status_code == 200
    echeance = _parse_utc(response.headers["X-Session-Expires-At"])
    assert echeance > datetime.now(UTC) + timedelta(hours=7, minutes=59)
    (stockee,) = query(database_path, "SELECT expires_at FROM auth_session")[0]
    assert datetime.fromisoformat(stockee).replace(tzinfo=UTC) == echeance


def test_duree_de_session_configurable(database_path: Path, account_app_ttl: TestClient) -> None:
    response = account_app_ttl.get("/api/auth/session")

    echeance = _parse_utc(response.json()["expires_at"])
    assert abs((echeance - (datetime.now(UTC) + timedelta(hours=1))).total_seconds()) < 60


@pytest.fixture
def account_app_ttl(database_path: Path):
    application = create_app(Settings(database_path=database_path, session_ttl_hours=1))
    with TestClient(application, base_url=BASE_URL) as test_client:
        application.state.auth_service.create_account(USERNAME, PASSWORD)
        assert _login(test_client).status_code == 204
        yield test_client


# --- Déconnexion ------------------------------------------------------------


def test_deconnexion_supprime_la_session_et_efface_le_cookie(
    auth_client: TestClient, database_path: Path
) -> None:
    ancien = auth_client.cookies[SESSION_COOKIE]

    response = auth_client.post("/api/auth/logout")

    assert response.status_code == 204
    cookie = _set_cookie_header(response).lower()
    assert cookie.startswith(f"{SESSION_COOKIE.lower()}=")
    assert "max-age=0" in cookie or "expires=thu, 01 jan 1970" in cookie
    assert query(database_path, "SELECT COUNT(*) FROM auth_session") == [(0,)]

    auth_client.cookies.set(SESSION_COOKIE, ancien, domain="testserver")
    apres = auth_client.get("/api/health")
    assert apres.status_code == 401
    assert apres.json()["code"] == "NON_AUTHENTIFIE"


# --- Requête d'un autre site -------------------------------------------------


@pytest.mark.parametrize(
    "entetes",
    [
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Origin": "https://testserver", "Sec-Fetch-Site": "cross-site"},
    ],
)
def test_requete_d_un_autre_site_refusee(
    client: TestClient, account: str, database_path: Path, entetes: dict[str, str]
) -> None:
    response = _login(client, headers=entetes)

    assert response.status_code == 403
    assert response.json() == {"code": "ORIGINE_REFUSEE", "params": {}, "details": []}
    assert query(database_path, "SELECT COUNT(*) FROM auth_session") == [(0,)]


def test_requete_de_meme_origine_acceptee(client: TestClient, account: str) -> None:
    response = _login(
        client, headers={"Origin": "https://testserver", "Sec-Fetch-Site": "same-origin"}
    )

    assert response.status_code == 204


def test_deconnexion_d_un_autre_site_refusee(
    auth_client: TestClient, database_path: Path
) -> None:
    response = auth_client.post("/api/auth/logout", headers={"Origin": "https://evil.example"})

    assert response.status_code == 403
    assert query(database_path, "SELECT COUNT(*) FROM auth_session") == [(1,)]


# --- En-têtes de sécurité ----------------------------------------------------

SECURITE = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "content-security-policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    ),
    "referrer-policy": "same-origin",
}


def _verifier_entetes(response, api: bool = True) -> None:
    for nom, valeur in SECURITE.items():
        assert response.headers.get(nom) == valeur, (nom, response.status_code)
    if api:
        assert response.headers.get("cache-control") == "no-store"


def test_entetes_de_securite_sur_les_reponses_api(auth_client: TestClient) -> None:
    for response in (
        auth_client.get("/api/health"),
        auth_client.get("/api/inconnue"),
        auth_client.post(LOGIN, json={}),
    ):
        _verifier_entetes(response)


def test_entetes_de_securite_sans_session_et_hors_api(client: TestClient) -> None:
    _verifier_entetes(client.get("/api/health"))
    _verifier_entetes(_login(client, headers={"Origin": "https://evil.example"}))
    hors_api = client.get("/api/docs")
    _verifier_entetes(hors_api, api=False)


def test_entetes_de_securite_sur_une_erreur_500(database_path: Path) -> None:
    from fastapi import APIRouter

    application = create_app(Settings(database_path=database_path))
    router = APIRouter(prefix="/api")

    @router.get("/panne")
    def panne() -> None:
        raise RuntimeError("panne simulée")

    application.include_router(router)
    with TestClient(application, base_url=BASE_URL, raise_server_exceptions=False) as c:
        response = c.get("/api/panne")

    assert response.status_code == 500
    assert response.json() == {"code": "ERREUR_INTERNE", "params": {}, "details": []}
    _verifier_entetes(response)


# --- Documentation de l'API ---------------------------------------------------


def test_documentation_servie_en_developpement(client: TestClient) -> None:
    assert client.get("/api/docs").status_code == 200
    assert client.get("/api/openapi.json").status_code == 200


def test_documentation_absente_hors_developpement(database_path: Path) -> None:
    application = create_app(Settings(environment="production", database_path=database_path))
    with TestClient(application, base_url=BASE_URL) as c:
        assert c.get("/api/docs").status_code == 404
        assert c.get("/api/openapi.json").status_code == 404
    assert "/api/auth/login" in application.openapi()["paths"]


# --- Revue : IP, ancienne session, identifiant, purge, cookie __Host- -------------


def test_le_blocage_porte_sur_l_adresse_du_client(
    app: FastAPI, client: TestClient, account: str
) -> None:
    for _ in range(5):
        assert _login(client, password="mauvais-mot-de-passe").status_code == 401
    assert _login(client).status_code == 429

    autre = TestClient(app, base_url=BASE_URL, client=("198.51.100.7", 4000))
    assert _login(autre).status_code == 204


def test_connexion_avec_un_cookie_valide_ferme_l_ancienne_session(
    auth_client: TestClient, database_path: Path
) -> None:
    ancien = auth_client.cookies[SESSION_COOKIE]

    assert _login(auth_client).status_code == 204

    nouveau = auth_client.cookies[SESSION_COOKIE]
    assert nouveau != ancien
    lignes = query(database_path, "SELECT token_hash FROM auth_session")
    assert lignes == [(hashlib.sha256(nouveau.encode()).hexdigest(),)]


def test_connexion_purge_les_sessions_echues(
    auth_client: TestClient, database_path: Path
) -> None:
    passe = (datetime.now(UTC) - timedelta(minutes=1)).replace(tzinfo=None)
    execute(database_path, "UPDATE auth_session SET expires_at = ?", (passe.isoformat(" "),))
    auth_client.cookies.clear()

    assert _login(auth_client).status_code == 204

    assert query(database_path, "SELECT COUNT(*) FROM auth_session") == [(1,)]


def test_identifiant_avec_espaces_accepte_comme_a_la_creation(
    client: TestClient, account: str
) -> None:
    assert _login(client, username=f"  {USERNAME} ").status_code == 204


def test_cookie_de_session_prefixe_host() -> None:
    assert SESSION_COOKIE == "__Host-edt_session"
