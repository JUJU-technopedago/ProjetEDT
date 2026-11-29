"""Format unique des erreurs ``{code, params, details}``."""

from __future__ import annotations

from typing import Any

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from edt.domain.codes import Code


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


class ApiError(Exception):
    """Erreur levée par une route ou une dépendance, rendue au format commun."""

    def __init__(
        self,
        status_code: int,
        code: Code,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        clear_session_cookie: bool = False,
    ) -> None:
        super().__init__(code.value)
        self.status_code = status_code
        self.code = code
        self.params = params or {}
        self.headers = headers
        self.clear_session_cookie = clear_session_cookie
