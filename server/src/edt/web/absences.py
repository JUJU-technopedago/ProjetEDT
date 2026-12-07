"""Absences datées d'un professeur (story 2.7).

Routes sous ``/api/establishments/{establishment_id}/teachers/{teacher_id}/absences``,
toutes protégées par ``require_establishment`` (établissement inexistant ou non rattaché =
``404 ETABLISSEMENT_INTROUVABLE``). Un professeur ou une absence inconnus, ou d'un autre
établissement = ``404 RESSOURCE_INTROUVABLE``. Un professeur archivé garde ses absences,
consultables et modifiables.

Une absence est l'intervalle semi-ouvert ``[start_date start_minute, end_date end_minute)``
(dates ISO, minutes depuis minuit, journée entière ``0 → 1440``), sans motif ni type.
Refus : ``422 ABSENCE_INVALIDE {field, step_minutes?}`` ; ``409 ABSENCE_CHEVAUCHEMENT``
(``params`` : l'absence existante) ; « Annuler » impossible : ``409 ANNULATION_IMPOSSIBLE``.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, StrictInt, StrictStr

from edt.application.absences import (
    AbsenceConflictError,
    AbsenceInput,
    AbsenceNotFoundError,
    AbsenceService,
    EstablishmentRuleError,
    TeacherNotFoundError,
)
from edt.domain.codes import Code
from edt.domain.ports import Establishment, TeacherAbsence
from edt.web.errors import ApiError, ErrorResponse
from edt.web.establishments import require_establishment

router = APIRouter(
    prefix="/establishments/{establishment_id}/teachers/{teacher_id}/absences",
    tags=["absences"],
    responses={404: {"model": ErrorResponse}},
)


def get_absence_service(request: Request) -> AbsenceService:
    return request.app.state.absence_service


Active = Annotated[Establishment, Depends(require_establishment)]
Service = Annotated[AbsenceService, Depends(get_absence_service)]


def _rule_error(exc: EstablishmentRuleError) -> ApiError:
    return ApiError(422, exc.code, exc.params)


def _conflict(exc: AbsenceConflictError) -> ApiError:
    return ApiError(409, exc.code, exc.params)


def _not_found() -> ApiError:
    return ApiError(404, Code.RESSOURCE_INTROUVABLE)


class AbsenceResponse(BaseModel):
    """Absence ``[start_date start_minute, end_date end_minute)`` d'un professeur."""

    id: int
    start_date: date
    start_minute: int
    end_date: date
    end_minute: int


class AbsenceRequest(BaseModel):
    """Absence saisie ; dates ISO ``AAAA-MM-JJ`` et minutes vérifiées par le serveur (heures
    sur le pas de saisie de l'établissement, fin strictement après le début). Types
    stricts : rien n'est converti."""

    start_date: StrictStr
    start_minute: StrictInt
    end_date: StrictStr
    end_minute: StrictInt

    def as_input(self) -> AbsenceInput:
        return (self.start_date, self.start_minute, self.end_date, self.end_minute)


def absence_response(item: TeacherAbsence) -> AbsenceResponse:
    absence = item.absence
    return AbsenceResponse(
        id=item.id,
        start_date=absence.start_date,
        start_minute=absence.start_minute,
        end_date=absence.end_date,
        end_minute=absence.end_minute,
    )


@router.get("", response_model=list[AbsenceResponse], operation_id="list_absences")
def list_absences(
    teacher_id: int, establishment: Active, service: Service
) -> list[AbsenceResponse]:
    """Absences du professeur (archivé compris), dans l'ordre chronologique."""
    try:
        return [absence_response(item) for item in service.list(establishment.id, teacher_id)]
    except TeacherNotFoundError:
        raise _not_found() from None


@router.post(
    "",
    status_code=201,
    response_model=AbsenceResponse,
    operation_id="create_absence",
    responses={409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def create_absence(
    teacher_id: int, body: AbsenceRequest, establishment: Active, service: Service
) -> AbsenceResponse:
    try:
        return absence_response(service.create(establishment.id, teacher_id, body.as_input()))
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except AbsenceConflictError as exc:
        raise _conflict(exc) from None
    except TeacherNotFoundError:
        raise _not_found() from None


@router.put(
    "/{absence_id}",
    response_model=AbsenceResponse,
    operation_id="replace_absence",
    responses={409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def replace_absence(
    teacher_id: int,
    absence_id: int,
    body: AbsenceRequest,
    establishment: Active,
    service: Service,
) -> AbsenceResponse:
    try:
        return absence_response(
            service.update(establishment.id, teacher_id, absence_id, body.as_input())
        )
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except AbsenceConflictError as exc:
        raise _conflict(exc) from None
    except (TeacherNotFoundError, AbsenceNotFoundError):
        raise _not_found() from None


@router.delete("/{absence_id}", status_code=204, operation_id="delete_absence")
def delete_absence(
    teacher_id: int, absence_id: int, establishment: Active, service: Service
) -> Response:
    try:
        service.delete(establishment.id, teacher_id, absence_id)
    except (TeacherNotFoundError, AbsenceNotFoundError):
        raise _not_found() from None
    return Response(status_code=204)


@router.post(
    "/{absence_id}/restore",
    status_code=204,
    operation_id="restore_absence",
    responses={409: {"model": ErrorResponse}},
)
def restore_absence(
    teacher_id: int,
    absence_id: int,
    body: AbsenceRequest,
    establishment: Active,
    service: Service,
) -> Response:
    """« Annuler » une suppression : recrée l'absence ``body`` avec le même id. Absence
    revenue ou place prise par une autre : ``409 ANNULATION_IMPOSSIBLE``."""
    try:
        service.restore(establishment.id, teacher_id, absence_id, body.as_input())
    except AbsenceConflictError as exc:
        raise _conflict(exc) from None
    except (TeacherNotFoundError, AbsenceNotFoundError):
        raise _not_found() from None
    return Response(status_code=204)
