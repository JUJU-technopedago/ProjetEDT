"""Journal d'accès maison : une ligne JSON par requête HTTP.

Champs : méthode, chemin (sans chaîne de requête), statut, durée en ms, et
``establishment_id`` pour une requête métier (posé par ``require_establishment``).
Jamais d'en-tête, de cookie ni de corps. Remplace le journal d'accès d'uvicorn.
"""

from __future__ import annotations

import asyncio
import logging
import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("edt.access")


class AccessLogMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # État partagé avec la requête (``request.state``) : relu après la réponse.
        state = scope.setdefault("state", {})
        started = time.perf_counter()
        status = 500
        response_started = False

        async def send_and_record(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = int(message["status"])
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, send_and_record)
        except asyncio.CancelledError:
            # Client parti avant la réponse : pas une erreur du serveur.
            if not response_started:
                status = 499
            raise
        except BaseException:
            # Après le début de la réponse, le client a reçu le vrai statut.
            if not response_started:
                status = 500
            raise
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            fields: dict[str, object] = {
                "method": scope.get("method", ""),
                "path": scope.get("path", ""),
                "status": status,
                "duration_ms": duration_ms,
            }
            establishment_id = state.get("establishment_id")
            if establishment_id is not None:
                fields["establishment_id"] = establishment_id
            logger.log(
                logging.ERROR if 500 <= status < 600 else logging.INFO, "requete", extra=fields
            )
