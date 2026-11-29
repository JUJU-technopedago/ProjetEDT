"""Application FastAPI : routeur ``/api`` et format d'erreur ``{code, params, details}``."""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import APIRouter, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from edt.domain.codes import Code

logger = logging.getLogger("edt")


class HealthResponse(BaseModel):
    """État de santé du serveur."""

    status: Literal["ok"]


class ErrorResponse(BaseModel):
    """Format unique des erreurs renvoyées par l'API."""

    code: str
    params: dict[str, Any]
    details: list[Any]


def error_response(
    status_code: int,
    code: Code,
    params: dict[str, Any] | None = None,
    details: list[Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(code=code.value, params=params or {}, details=details or [])
    return JSONResponse(
        status_code=status_code, content=jsonable_encoder(body), headers=headers
    )


router = APIRouter(
    prefix="/api",
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)


@router.get("/health", response_model=HealthResponse, operation_id="get_health")
def get_health() -> HealthResponse:
    return HealthResponse(status="ok")


async def _http_exception_handler(
    _request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    headers = getattr(exc, "headers", None)
    if exc.status_code == 404:
        return error_response(404, Code.RESSOURCE_INTROUVABLE, headers=headers)
    if exc.status_code >= 500:
        return error_response(exc.status_code, Code.ERREUR_INTERNE, headers=headers)
    return error_response(exc.status_code, Code.REQUETE_INVALIDE, headers=headers)


async def _validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = [
        {"loc": list(err.get("loc", ())), "type": err.get("type", "")}
        for err in exc.errors()
    ]
    return error_response(422, Code.REQUETE_INVALIDE, details=details)


async def _unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("erreur non gérée", exc_info=exc)
    return error_response(500, Code.ERREUR_INTERNE)


def create_app() -> FastAPI:
    application = FastAPI(
        title="Emploi du temps",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    application.include_router(router)
    application.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    application.add_exception_handler(RequestValidationError, _validation_exception_handler)
    application.add_exception_handler(Exception, _unhandled_exception_handler)
    return application


app = create_app()
