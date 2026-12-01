"""Établissements du compte connecté et dépendance d'appartenance ``require_establishment``.

Toute route métier vit sous ``/api/establishments/{establishment_id}/…`` et dépend de
``require_establishment`` : l'appartenance du compte est vérifiée à chaque requête, et un
établissement inexistant ou non rattaché reçoit la même réponse ``404
ETABLISSEMENT_INTROUVABLE`` (jamais 403, pour ne pas révéler son existence).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from edt.application.auth import SessionInfo
from edt.application.establishments import EstablishmentNotFoundError, EstablishmentService
from edt.domain.codes import Code
from edt.domain.establishment import is_configured
from edt.domain.ports import Establishment
from edt.web.auth import current_session
from edt.web.errors import ApiError, ErrorResponse

# Lu par le journal d'accès (edt.web.access_log) : chaque ligne d'une requête métier le porte.
ESTABLISHMENT_ID_STATE = "establishment_id"


def get_establishment_service(request: Request) -> EstablishmentService:
    return request.app.state.establishment_service


def require_establishment(
    establishment_id: int,
    request: Request,
    session: Annotated[SessionInfo, Depends(current_session)],
    service: Annotated[EstablishmentService, Depends(get_establishment_service)],
) -> Establishment:
    """Établissement du chemin, si le compte connecté y est rattaché ; sinon 404."""
    try:
        establishment = service.get_for_account(session.account_id, establishment_id)
    except EstablishmentNotFoundError:
        raise ApiError(404, Code.ETABLISSEMENT_INTROUVABLE) from None
    setattr(request.state, ESTABLISHMENT_ID_STATE, establishment.id)
    return establishment


class EstablishmentResponse(BaseModel):
    """Établissement accessible au compte connecté."""

    id: int
    name: str
    # Réglé quand son pays l'est (story 2.1) : sinon, l'entrée mène à l'onglet Réglages.
    configured: bool
    # ``None`` sans logo ; change à chaque envoi (``GET …/logo?v=…``).
    logo_version: str | None


def _response(establishment: Establishment) -> EstablishmentResponse:
    return EstablishmentResponse(
        id=establishment.id,
        name=establishment.name,
        configured=is_configured(EstablishmentService.settings_of(establishment)),
        logo_version=establishment.logo_version,
    )


router = APIRouter(prefix="/establishments", tags=["establishments"])


@router.get(
    "",
    response_model=list[EstablishmentResponse],
    operation_id="list_establishments",
)
def list_establishments(
    session: Annotated[SessionInfo, Depends(current_session)],
    service: Annotated[EstablishmentService, Depends(get_establishment_service)],
) -> list[EstablishmentResponse]:
    return [_response(e) for e in service.list_for_account(session.account_id)]


@router.get(
    "/{establishment_id}",
    response_model=EstablishmentResponse,
    operation_id="get_establishment",
    responses={404: {"model": ErrorResponse}},
)
def get_establishment(
    establishment: Annotated[Establishment, Depends(require_establishment)],
) -> EstablishmentResponse:
    return _response(establishment)
