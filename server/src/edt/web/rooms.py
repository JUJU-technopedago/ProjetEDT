"""Salles de l'établissement actif (story 2.2).

Routes sous ``/api/establishments/{establishment_id}/rooms``, toutes protégées par
``require_establishment`` (établissement inexistant ou non rattaché = ``404
ETABLISSEMENT_INTROUVABLE``). Une salle inconnue ou d'un autre établissement =
``404 RESSOURCE_INTROUVABLE``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from edt.application.rooms import EstablishmentRuleError, RoomNotFoundError, RoomService
from edt.domain.codes import Code
from edt.domain.ports import Establishment, Room
from edt.web.errors import ApiError, ErrorResponse
from edt.web.establishments import require_establishment

router = APIRouter(
    prefix="/establishments/{establishment_id}/rooms",
    tags=["rooms"],
    responses={404: {"model": ErrorResponse}},
)


def get_room_service(request: Request) -> RoomService:
    return request.app.state.room_service


Active = Annotated[Establishment, Depends(require_establishment)]
Service = Annotated[RoomService, Depends(get_room_service)]


def _rule_error(exc: EstablishmentRuleError) -> ApiError:
    return ApiError(422, exc.code, exc.params)


def _room_not_found() -> ApiError:
    return ApiError(404, Code.RESSOURCE_INTROUVABLE)


class RoomResponse(BaseModel):
    """Salle de l'établissement."""

    id: int
    name: str


class RoomRequest(BaseModel):
    """Nom de la salle ; la règle (1–40 caractères, unique) est vérifiée par le serveur."""

    name: str


class RoomState(BaseModel):
    """État d'une salle pour « Annuler »."""

    name: str


class RestoreRequest(BaseModel):
    """« Annuler » : si la salle est dans l'état ``expected``, rétablir ``previous``.

    ``null`` = salle absente : ``previous`` nul supprime la salle, ``expected`` nul la
    recrée avec le même id. Sinon ``422 ANNULATION_IMPOSSIBLE``.
    """

    expected: RoomState | None
    previous: RoomState | None


def _response(room: Room) -> RoomResponse:
    return RoomResponse(id=room.id, name=room.name)


@router.get("", response_model=list[RoomResponse], operation_id="list_rooms")
def list_rooms(establishment: Active, service: Service) -> list[RoomResponse]:
    return [_response(room) for room in service.list(establishment.id)]


@router.post(
    "",
    status_code=201,
    response_model=RoomResponse,
    operation_id="create_room",
    responses={422: {"model": ErrorResponse}},
)
def create_room(body: RoomRequest, establishment: Active, service: Service) -> RoomResponse:
    try:
        return _response(service.create(establishment.id, body.name))
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None


@router.put(
    "/{room_id}",
    response_model=RoomResponse,
    operation_id="rename_room",
    responses={422: {"model": ErrorResponse}},
)
def rename_room(
    room_id: int, body: RoomRequest, establishment: Active, service: Service
) -> RoomResponse:
    try:
        return _response(service.rename(establishment.id, room_id, body.name))
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except RoomNotFoundError:
        raise _room_not_found() from None


@router.delete("/{room_id}", status_code=204, operation_id="delete_room")
def delete_room(room_id: int, establishment: Active, service: Service) -> Response:
    try:
        service.delete(establishment.id, room_id)
    except RoomNotFoundError:
        raise _room_not_found() from None
    return Response(status_code=204)


@router.post(
    "/{room_id}/restore",
    status_code=204,
    operation_id="restore_room",
    responses={422: {"model": ErrorResponse}},
)
def restore_room(
    room_id: int, body: RestoreRequest, establishment: Active, service: Service
) -> Response:
    try:
        service.restore(
            establishment.id,
            room_id,
            None if body.expected is None else body.expected.name,
            None if body.previous is None else body.previous.name,
        )
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except RoomNotFoundError:
        raise _room_not_found() from None
    return Response(status_code=204)
