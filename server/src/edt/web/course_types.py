"""Types de cours de l'établissement actif (story 2.3).

Routes sous ``/api/establishments/{establishment_id}/course-types``, toutes protégées par
``require_establishment`` (établissement inexistant ou non rattaché = ``404
ETABLISSEMENT_INTROUVABLE``). Un type de cours inconnu ou d'un autre établissement =
``404 RESSOURCE_INTROUVABLE``. Temps en minutes entières, jours ISO (1 = lundi).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, StrictFloat, StrictInt

from edt.application.course_types import (
    Coherence,
    CourseTypeInput,
    CourseTypeNotFoundError,
    CourseTypeService,
    EstablishmentRuleError,
)
from edt.domain.codes import Code
from edt.domain.ports import CourseType, Establishment
from edt.web.errors import ApiError, ErrorResponse
from edt.web.establishments import require_establishment

router = APIRouter(
    prefix="/establishments/{establishment_id}/course-types",
    tags=["course-types"],
    responses={404: {"model": ErrorResponse}},
)


def get_course_type_service(request: Request) -> CourseTypeService:
    return request.app.state.course_type_service


Active = Annotated[Establishment, Depends(require_establishment)]
Service = Annotated[CourseTypeService, Depends(get_course_type_service)]

# Nombre saisi : la règle (entier, bornes) est vérifiée par le domaine, qui désigne le
# champ refusé ; ``null`` = cellule vide. Types stricts : ni ``true`` ni ``"540"`` convertis.
Number = StrictInt | StrictFloat | None
# Jours saisis : ``null`` (ou liste vide) refusé par le domaine avec ``field``.
Weekdays = list[StrictInt] | None


def _rule_error(exc: EstablishmentRuleError) -> ApiError:
    return ApiError(422, exc.code, exc.params)


def _not_found() -> ApiError:
    return ApiError(404, Code.RESSOURCE_INTROUVABLE)


class CoherenceResponse(BaseModel):
    """Cohérence du volume avec les horaires : ``COHERENCE_OK {planned_minutes}`` ou
    l'avertissement ``VOLUME_INCOHERENT {planned_minutes, possible_minutes}``."""

    code: str
    params: dict[str, int]


class CourseTypeResponse(BaseModel):
    """Type de cours de l'établissement, avec sa cohérence volume/horaires."""

    id: int
    name: str
    weekdays: list[int]
    start_minute: int
    end_minute: int
    session_weeks: int
    planned_minutes: int
    coherence: CoherenceResponse


class CourseTypeRequest(BaseModel):
    """Type de cours saisi ; toutes les règles sont vérifiées par le serveur."""

    name: str
    weekdays: Weekdays
    start_minute: Number
    end_minute: Number
    session_weeks: Number
    planned_minutes: Number

    def as_input(self) -> CourseTypeInput:
        return (
            self.name,
            self.weekdays,
            self.start_minute,
            self.end_minute,
            self.session_weeks,
            self.planned_minutes,
        )


class CourseTypeState(BaseModel):
    """État complet d'un type de cours pour « Annuler »."""

    name: str
    weekdays: list[int]
    start_minute: int
    end_minute: int
    session_weeks: int
    planned_minutes: int

    def as_input(self) -> CourseTypeInput:
        return (
            self.name,
            self.weekdays,
            self.start_minute,
            self.end_minute,
            self.session_weeks,
            self.planned_minutes,
        )


class RestoreCourseTypeRequest(BaseModel):
    """« Annuler » : si le type de cours est exactement dans l'état ``expected``, rétablir
    ``previous``.

    ``null`` = type absent : ``previous`` nul le supprime, ``expected`` nul le recrée avec
    le même id. Sinon ``422 ANNULATION_IMPOSSIBLE``.
    """

    expected: CourseTypeState | None
    previous: CourseTypeState | None


class CourseTypeDraft(BaseModel):
    """Ligne en cours de saisie (champs éventuellement absents ou invalides)."""

    weekdays: Weekdays = None
    start_minute: Number = None
    end_minute: Number = None
    session_weeks: Number = None
    planned_minutes: Number = None


class DraftCoherenceResponse(BaseModel):
    """Cohérence du brouillon ; ``null`` s'il est incomplet ou invalide."""

    coherence: CoherenceResponse | None


def _coherence(result: Coherence) -> CoherenceResponse:
    return CoherenceResponse(code=result.code.value, params=result.params)


def _response(course_type: CourseType) -> CourseTypeResponse:
    return CourseTypeResponse(
        id=course_type.id,
        name=course_type.name,
        weekdays=list(course_type.weekdays),
        start_minute=course_type.start_minute,
        end_minute=course_type.end_minute,
        session_weeks=course_type.session_weeks,
        planned_minutes=course_type.planned_minutes,
        coherence=_coherence(CourseTypeService.coherence_of(course_type)),
    )


@router.get("", response_model=list[CourseTypeResponse], operation_id="list_course_types")
def list_course_types(establishment: Active, service: Service) -> list[CourseTypeResponse]:
    return [_response(course_type) for course_type in service.list(establishment.id)]


@router.post(
    "",
    status_code=201,
    response_model=CourseTypeResponse,
    operation_id="create_course_type",
    responses={422: {"model": ErrorResponse}},
)
def create_course_type(
    body: CourseTypeRequest, establishment: Active, service: Service
) -> CourseTypeResponse:
    try:
        return _response(service.create(establishment.id, body.as_input()))
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None


@router.post(
    "/coherence",
    response_model=DraftCoherenceResponse,
    operation_id="check_course_type_coherence",
)
def check_coherence(
    body: CourseTypeDraft, establishment: Active, service: Service
) -> DraftCoherenceResponse:
    """Cohérence volume/horaires d'une ligne en cours de saisie ; rien n'est enregistré."""
    result = service.draft_coherence(
        body.weekdays,
        body.start_minute,
        body.end_minute,
        body.session_weeks,
        body.planned_minutes,
    )
    return DraftCoherenceResponse(coherence=None if result is None else _coherence(result))


@router.put(
    "/{course_type_id}",
    response_model=CourseTypeResponse,
    operation_id="replace_course_type",
    responses={422: {"model": ErrorResponse}},
)
def replace_course_type(
    course_type_id: int, body: CourseTypeRequest, establishment: Active, service: Service
) -> CourseTypeResponse:
    try:
        return _response(service.replace(establishment.id, course_type_id, body.as_input()))
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except CourseTypeNotFoundError:
        raise _not_found() from None


@router.delete("/{course_type_id}", status_code=204, operation_id="delete_course_type")
def delete_course_type(course_type_id: int, establishment: Active, service: Service) -> Response:
    try:
        service.delete(establishment.id, course_type_id)
    except CourseTypeNotFoundError:
        raise _not_found() from None
    return Response(status_code=204)


@router.post(
    "/{course_type_id}/restore",
    status_code=204,
    operation_id="restore_course_type",
    responses={422: {"model": ErrorResponse}},
)
def restore_course_type(
    course_type_id: int, body: RestoreCourseTypeRequest, establishment: Active, service: Service
) -> Response:
    try:
        service.restore(
            establishment.id,
            course_type_id,
            None if body.expected is None else body.expected.as_input(),
            None if body.previous is None else body.previous.as_input(),
        )
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except CourseTypeNotFoundError:
        raise _not_found() from None
    return Response(status_code=204)
