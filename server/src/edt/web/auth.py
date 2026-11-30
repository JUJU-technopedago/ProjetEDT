"""Routes d'authentification et dépendance de session du routeur ``/api``."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from edt.application.auth import AuthError, AuthService, SessionInfo
from edt.domain.codes import Code
from edt.web.errors import ApiError, ErrorResponse
from edt.web.security import SESSION_EXPIRES_STATE

# Préfixe « __Host- » : le navigateur exige Secure, Path=/ et aucun Domain.
SESSION_COOKIE = "__Host-edt_session"
LOGIN_PATH = "/api/auth/login"

# Seules routes /api accessibles sans session (méthode, chemin).
PUBLIC_ROUTES: frozenset[tuple[str, str]] = frozenset({("POST", LOGIN_PATH)})

_STATUS = {
    Code.IDENTIFIANTS_INCORRECTS: 401,
    Code.NON_AUTHENTIFIE: 401,
    Code.SESSION_EXPIREE: 401,
    Code.TROP_DE_TENTATIVES: 429,
}


def _api_error(exc: AuthError) -> ApiError:
    status = _STATUS.get(exc.code, 400)
    headers = None
    if exc.code is Code.TROP_DE_TENTATIVES:
        headers = {"Retry-After": str(int(exc.params.get("wait_minutes", 1)) * 60)}
    return ApiError(
        status,
        exc.code,
        exc.params,
        headers=headers,
        clear_session_cookie=exc.code in {Code.NON_AUTHENTIFIE, Code.SESSION_EXPIREE},
    )


def get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth_service


def _is_public(request: Request) -> bool:
    # Double contrôle : chemin demandé exact et route effectivement servie.
    endpoint = getattr(request.scope.get("route"), "endpoint", None)
    return (
        request.method,
        request.scope.get("path"),
    ) in PUBLIC_ROUTES and endpoint in _PUBLIC_ENDPOINTS


def require_session(
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> SessionInfo | None:
    """Dépendance du routeur ``/api`` : exige une session valide et la fait glisser."""
    if _is_public(request):
        return None
    try:
        session = service.authenticate(request.cookies.get(SESSION_COOKIE))
    except AuthError as exc:
        raise _api_error(exc) from None
    request.state.session = session
    setattr(request.state, SESSION_EXPIRES_STATE, session.expires_at)
    return session


def current_session(request: Request) -> SessionInfo:
    session = getattr(request.state, "session", None)
    if session is None:  # pragma: no cover - garanti par require_session
        raise ApiError(401, Code.NON_AUTHENTIFIE, clear_session_cookie=True)
    return session


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=1024)


class SessionResponse(BaseModel):
    """Session en cours."""

    username: str
    expires_at: datetime


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        path="/",
        secure=True,
        httponly=True,
        samesite="strict",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="strict"
    )


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    status_code=204,
    operation_id="login",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
async def login(
    body: LoginRequest,
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> Response:
    # Adresse réelle du client : derrière Caddy, uvicorn (--proxy-headers) la lit
    # dans X-Forwarded-For, que Caddy réécrit (celui envoyé par le client est ignoré).
    client_ip = request.client.host if request.client else "inconnue"
    try:
        # Argon2 est coûteux : hors de la boucle d'événements.
        new_session = await run_in_threadpool(
            service.login,
            body.username.strip(),  # comme la CLI à la création du compte
            body.password,
            client_ip,
            request.cookies.get(SESSION_COOKIE),
        )
    except AuthError as exc:
        raise _api_error(exc) from None
    response = Response(status_code=204)
    set_session_cookie(response, new_session.token)
    setattr(request.state, SESSION_EXPIRES_STATE, new_session.expires_at)
    return response


@router.post(
    "/logout",
    status_code=204,
    operation_id="logout",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
def logout(
    request: Request,
    session: Annotated[SessionInfo, Depends(current_session)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> Response:
    service.logout(session.token_hash)
    setattr(request.state, SESSION_EXPIRES_STATE, None)
    response = Response(status_code=204)
    clear_session_cookie(response)
    return response


@router.get(
    "/session",
    response_model=SessionResponse,
    operation_id="get_session",
    responses={401: {"model": ErrorResponse}},
)
def get_session(
    session: Annotated[SessionInfo, Depends(current_session)],
) -> SessionResponse:
    return SessionResponse(username=session.username, expires_at=session.expires_at)


_PUBLIC_ENDPOINTS: frozenset[object] = frozenset({login})
