"""Middleware de sécurité : anti-CSRF, en-têtes de sécurité, échéance de session.

Middleware ASGI pur, pour que les en-têtes soient posés sur toutes les réponses,
y compris les erreurs 500 (rendues ici, avant le ``ServerErrorMiddleware`` de Starlette).
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from edt.domain.codes import Code
from edt.web.errors import error_response

logger = logging.getLogger("edt")

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
SESSION_EXPIRES_STATE = "session_expires_at"
SESSION_EXPIRES_HEADER = "X-Session-Expires-At"

CONTENT_SECURITY_POLICY = "; ".join(
    (
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    )
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "Referrer-Policy": "same-origin",
}


def format_utc(value: datetime) -> str:
    """Horodatage UTC ISO 8601 au format ``2026-11-29T20:00:00Z``."""
    return value.isoformat().replace("+00:00", "Z")


def _is_api(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


def _origin_refused(headers: Headers) -> bool:
    if headers.get("sec-fetch-site", "").lower() == "cross-site":
        return True
    origin = headers.get("origin")
    if origin is None:
        # Pas d'Origin : pas un navigateur multi-sites (SameSite=Strict couvre le reste).
        return False
    host = headers.get("host", "")
    try:
        parts = urlsplit(origin)
    except ValueError:
        return True
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        return True  # « null » ou origine opaque
    return parts.netloc.lower() != host.lower()


class SecurityMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path: str = scope.get("path", "")
        api = _is_api(path)
        state: dict[str, Any] = scope.setdefault("state", {})
        state.pop(SESSION_EXPIRES_STATE, None)
        started = False

        async def send_with_headers(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
                if api:
                    headers["Cache-Control"] = "no-store"
                expires_at = state.get(SESSION_EXPIRES_STATE)
                if isinstance(expires_at, datetime):
                    headers[SESSION_EXPIRES_HEADER] = format_utc(expires_at)
            await send(message)

        if api and scope.get("method", "") in UNSAFE_METHODS:
            if _origin_refused(Headers(scope=scope)):
                response = error_response(403, Code.ORIGINE_REFUSEE)
                await response(scope, receive, send_with_headers)
                return

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception:
            if not started:
                state.pop(SESSION_EXPIRES_STATE, None)
                response = error_response(500, Code.ERREUR_INTERNE)
                await response(scope, receive, send_with_headers)
            raise
