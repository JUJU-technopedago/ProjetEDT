"""Réglages de l'établissement actif (story 2.1) : réglages, logo, état des onglets.

Toutes les routes vivent sous ``/api/establishments/{establishment_id}`` et dépendent de
``require_establishment`` : établissement inexistant ou non rattaché = ``404
ETABLISSEMENT_INTROUVABLE``.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, WithJsonSchema
from starlette.concurrency import run_in_threadpool

from edt.application.establishments import (
    LOGO_MEDIA_TYPES,
    EstablishmentNotFoundError,
    EstablishmentRuleError,
    EstablishmentService,
    TimeStepConflictError,
)
from edt.domain.codes import Code
from edt.domain.establishment import (
    FRANCE,
    FRANCE_HOLIDAY_ZONES,
    LOGO_MAX_BYTES,
)
from edt.domain.ports import Establishment
from edt.web.errors import ApiError, ErrorResponse
from edt.web.establishments import get_establishment_service, require_establishment

router = APIRouter(
    prefix="/establishments/{establishment_id}",
    tags=["establishments"],
    responses={404: {"model": ErrorResponse}},
)

Active = Annotated[Establishment, Depends(require_establishment)]
Service = Annotated[EstablishmentService, Depends(get_establishment_service)]


def _rule_error(exc: EstablishmentRuleError) -> ApiError:
    return ApiError(422, exc.code, exc.params)


def _not_found() -> ApiError:
    # Établissement supprimé entre la vérification d'appartenance et l'écriture.
    return ApiError(404, Code.ETABLISSEMENT_INTROUVABLE)


class SettingsResponse(BaseModel):
    """Réglages de l'établissement (sans le logo, servi par ``GET …/logo``)."""

    name: str
    country_code: str | None
    holiday_zone: str | None
    overtime_threshold_pct: int
    time_step_minutes: Literal[30, 60]
    date_input_format: Literal["DD/MM/YYYY", "YYYY/MM/DD"]
    has_logo: bool


class SettingsRequest(BaseModel):
    """Remplace nom, pays, zone, seuil, pas de saisie et format des dates. Les règles sont vérifiées par le
    serveur (codes 422) ; passer à un pas que des plages existantes ne suivent pas est
    refusé (``409 PAS_HORAIRE_INCOMPATIBLE``)."""

    name: str
    country_code: str | None
    holiday_zone: str | None = None
    # Valeur JSON reçue telle quelle (ni texte ni booléen convertis en nombre) : la règle
    # (entier 0–100) est vérifiée par le domaine, qui refuse le reste avec
    # ``SEUIL_HORS_BORNES``. Le contrat annonce un nombre ou ``null``.
    overtime_threshold_pct: Annotated[
        Any, WithJsonSchema({"anyOf": [{"type": "number"}, {"type": "null"}]})
    ]
    # Pas de saisie des horaires (story 2.9), requis : 30 ou 60, sinon
    # ``PAS_HORAIRE_INVALIDE`` (même principe que le seuil : le domaine juge).
    time_step_minutes: Annotated[
        Any, WithJsonSchema({"anyOf": [{"type": "number"}, {"type": "null"}]})
    ]
    # Format de saisie des dates (story 2.11), requis : ``DD/MM/YYYY`` ou ``YYYY/MM/DD``,
    # sinon ``FORMAT_DATE_INVALIDE`` (le domaine juge, comme pour le pas).
    date_input_format: Annotated[
        Any, WithJsonSchema({"anyOf": [{"type": "string"}, {"type": "null"}]})
    ]


def _settings(establishment: Establishment) -> SettingsResponse:
    return SettingsResponse(
        name=establishment.name,
        country_code=establishment.country_code,
        holiday_zone=establishment.holiday_zone,
        overtime_threshold_pct=establishment.overtime_threshold_pct,
        time_step_minutes=establishment.time_step_minutes,
        date_input_format=establishment.date_input_format,
        has_logo=establishment.logo_version is not None,
    )


@router.get("/settings", response_model=SettingsResponse, operation_id="get_establishment_settings")
def get_settings(establishment: Active) -> SettingsResponse:
    return _settings(establishment)


@router.put(
    "/settings",
    response_model=SettingsResponse,
    operation_id="update_establishment_settings",
    responses={409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def update_settings(
    body: SettingsRequest, establishment: Active, service: Service
) -> SettingsResponse:
    try:
        updated = service.update_settings(
            establishment.id,
            body.name,
            body.country_code,
            body.holiday_zone,
            body.overtime_threshold_pct,
            body.time_step_minutes,
            body.date_input_format,
        )
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except TimeStepConflictError as exc:
        raise ApiError(409, Code.PAS_HORAIRE_INCOMPATIBLE, {"count": exc.count}) from None
    except EstablishmentNotFoundError:
        raise _not_found() from None
    return _settings(updated)


async def _read_limited(request: Request) -> bytes | None:
    """Corps de la requête, ou ``None`` s'il dépasse la taille maximale du logo."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > LOGO_MAX_BYTES:
        return None
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > LOGO_MAX_BYTES:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


@router.put(
    "/logo",
    status_code=204,
    operation_id="upload_establishment_logo",
    responses={422: {"model": ErrorResponse}},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                media_type: {"schema": {"type": "string", "format": "binary"}}
                for media_type in LOGO_MEDIA_TYPES
            },
        }
    },
)
async def upload_logo(request: Request, establishment: Active, service: Service) -> Response:
    media_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    data = await _read_limited(request)
    if data is None:
        raise ApiError(422, Code.LOGO_TROP_LOURD)
    try:
        # Pillow, resvg et SQLite sont bloquants : hors de la boucle d'événements.
        await run_in_threadpool(service.set_logo, establishment.id, data, media_type)
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except EstablishmentNotFoundError:
        raise _not_found() from None
    return Response(status_code=204)


@router.delete("/logo", status_code=204, operation_id="delete_establishment_logo")
def delete_logo(establishment: Active, service: Service) -> Response:
    try:
        service.remove_logo(establishment.id)
    except EstablishmentNotFoundError:
        raise _not_found() from None
    return Response(status_code=204)


@router.get(
    "/logo",
    operation_id="get_establishment_logo",
    response_class=Response,
    responses={200: {"content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}}},
)
def get_logo(establishment: Active, service: Service) -> Response:
    png = service.get_logo(establishment.id)
    if png is None:
        raise ApiError(404, Code.RESSOURCE_INTROUVABLE)
    return Response(content=png, media_type="image/png")


TabName = Literal["reglages", "types-de-cours", "salles", "professeurs", "jours-feries"]
TabState = Literal["todo", "done", "warning", "blocking"]


class TabSummary(BaseModel):
    """Résumé de l'onglet : code du catalogue et ses paramètres."""

    code: str
    params: dict[str, Any] = Field(default_factory=dict)


class TabStatusResponse(BaseModel):
    """État d'un onglet de la page Établissement, calculé par le serveur."""

    tab: TabName
    state: TabState
    summary: TabSummary


@router.get(
    "/tabs", response_model=list[TabStatusResponse], operation_id="get_establishment_tabs"
)
def get_tabs(establishment: Active, service: Service) -> list[TabStatusResponse]:
    return [
        TabStatusResponse.model_validate(
            {
                "tab": status.tab,
                "state": status.state,
                "summary": {"code": status.summary_code.value, "params": status.summary_params},
            }
        )
        for status in service.tabs(establishment)
    ]


# --- Référentiel : pays pris en charge et zones (indépendant de l'établissement) ---------

countries_router = APIRouter(tags=["establishments"])


class RegionResponse(BaseModel):
    """Région d'un pays (subdivision nommée de python-holidays) : code et nom."""

    code: str
    name: str


class CountryResponse(BaseModel):
    """Pays pris en charge ; ``holiday_zones`` non vide pour la France seulement ;
    ``regions`` vide pour la France et les pays sans région."""

    code: str
    holiday_zones: list[str]
    regions: list[RegionResponse]


@countries_router.get(
    "/countries", response_model=list[CountryResponse], operation_id="list_countries"
)
def list_countries(service: Service) -> list[CountryResponse]:
    """Pays couverts par python-holidays (liste calculée), triés par code."""
    return [
        CountryResponse(
            code=code,
            holiday_zones=list(FRANCE_HOLIDAY_ZONES) if code == FRANCE else [],
            regions=[
                RegionResponse(code=region, name=name) for region, name in service.regions(code)
            ],
        )
        for code in service.countries()
    ]
