"""Professeurs de l'établissement actif (story 2.4).

Routes sous ``/api/establishments/{establishment_id}/teachers``, toutes protégées par
``require_establishment`` (établissement inexistant ou non rattaché = ``404
ETABLISSEMENT_INTROUVABLE``). Un professeur inconnu ou d'un autre établissement = ``404
RESSOURCE_INTROUVABLE``. Volume en minutes entières ; niveaux CECRL ``A1`` à ``C2``.

Aucune route ne supprime un professeur : il est archivé (AD-14). Seul l'« Annuler » d'une
création (``restore`` avec ``previous`` nul) retire la ligne.

Indisponibilités récurrentes (story 2.5) : ``PUT /{teacher_id}/unavailability`` remplace
toutes les plages d'un professeur actif ; chaque réponse porte ``weekly_unavailability``.
Absences datées (story 2.7) : chaque réponse porte ``next_absence`` et ``absence_count``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, StrictBool, StrictFloat, StrictInt, StrictStr

from edt.application.teachers import (
    EstablishmentRuleError,
    NamedTeacher,
    TeacherInput,
    TeacherNotFoundError,
    TeacherService,
    TeacherStateInput,
)
from edt.domain.codes import Code
from edt.domain.ports import Establishment
from edt.web.absences import AbsenceResponse, absence_response
from edt.web.errors import ApiError, ErrorResponse
from edt.web.establishments import require_establishment

router = APIRouter(
    prefix="/establishments/{establishment_id}/teachers",
    tags=["teachers"],
    responses={404: {"model": ErrorResponse}},
)


def get_teacher_service(request: Request) -> TeacherService:
    return request.app.state.teacher_service


Active = Annotated[Establishment, Depends(require_establishment)]
Service = Annotated[TeacherService, Depends(get_teacher_service)]

# Valeurs saisies : les règles (bornes, niveaux connus) sont vérifiées par le domaine, qui
# désigne le champ refusé ; ``null`` = cellule vide. Types stricts : rien n'est converti.
Name = StrictStr | None
Levels = list[StrictStr] | None
Number = StrictInt | StrictFloat | None


def _rule_error(exc: EstablishmentRuleError) -> ApiError:
    return ApiError(422, exc.code, exc.params)


def _not_found() -> ApiError:
    return ApiError(404, Code.RESSOURCE_INTROUVABLE)


class UnavailabilitySlotResponse(BaseModel):
    """Plage hebdomadaire ``[start_minute, end_minute)`` du jour ISO ``weekday`` (1–6)."""

    weekday: int
    start_minute: int
    end_minute: int


class TeacherResponse(BaseModel):
    """Professeur de l'établissement. ``display_name`` : forme affichée hors de la fiche
    (« Sophie M. », suivie de « #id » si un autre professeur la partage)."""

    id: int
    first_name: str
    last_name: str
    allowed_levels: list[str]
    preferred_levels: list[str]
    planned_minutes: int
    archived: bool
    display_name: str
    weekly_unavailability: list[UnavailabilitySlotResponse]
    # Résumé des absences datées (story 2.7) : la prochaine (en cours ou à venir, ``null``
    # sans), et leur nombre total, passées comprises.
    next_absence: AbsenceResponse | None
    absence_count: int


class TeacherRequest(BaseModel):
    """Professeur saisi ; toutes les règles sont vérifiées par le serveur."""

    first_name: Name
    last_name: Name
    allowed_levels: Levels
    preferred_levels: Levels
    planned_minutes: Number

    def as_input(self) -> TeacherInput:
        return (
            self.first_name,
            self.last_name,
            self.allowed_levels,
            self.preferred_levels,
            self.planned_minutes,
        )


class TeacherState(BaseModel):
    """État complet d'un professeur pour « Annuler ». Types stricts : rien n'est converti."""

    first_name: StrictStr
    last_name: StrictStr
    allowed_levels: list[StrictStr]
    preferred_levels: list[StrictStr]
    planned_minutes: StrictInt
    archived: StrictBool

    def as_input(self) -> TeacherStateInput:
        fields: TeacherInput = (
            self.first_name,
            self.last_name,
            self.allowed_levels,
            self.preferred_levels,
            self.planned_minutes,
        )
        return fields, self.archived


class UnavailabilitySlotRequest(BaseModel):
    """Plage saisie ; jours et bornes sont vérifiés par le domaine (``null`` = vide)."""

    weekday: Number
    start_minute: Number
    end_minute: Number


class UnavailabilityRequest(BaseModel):
    """Toutes les indisponibilités récurrentes du professeur (``[]`` : toujours disponible).
    Le serveur fusionne les plages qui se touchent ou se recouvrent, puis les trie."""

    # Au plus une plage par cellule de la grille (6 jours × 30 cellules).
    weekly_unavailability: list[UnavailabilitySlotRequest] = Field(max_length=180)

    def as_input(self) -> list[tuple[object, object, object]]:
        return [
            (slot.weekday, slot.start_minute, slot.end_minute)
            for slot in self.weekly_unavailability
        ]


class RestoreTeacherRequest(BaseModel):
    """« Annuler » : si le professeur est exactement dans l'état ``expected``, rétablir
    ``previous``. ``previous`` nul retire un professeur tout juste créé et jamais modifié.
    Sinon ``422 ANNULATION_IMPOSSIBLE``.
    """

    expected: TeacherState
    previous: TeacherState | None


def _response(named: NamedTeacher) -> TeacherResponse:
    teacher = named.teacher
    return TeacherResponse(
        id=teacher.id,
        first_name=teacher.first_name,
        last_name=teacher.last_name,
        allowed_levels=list(teacher.allowed_levels),
        preferred_levels=list(teacher.preferred_levels),
        planned_minutes=teacher.planned_minutes,
        archived=teacher.archived,
        display_name=named.display_name,
        weekly_unavailability=[
            UnavailabilitySlotResponse(
                weekday=slot.weekday, start_minute=slot.start_minute, end_minute=slot.end_minute
            )
            for slot in teacher.weekly_unavailability
        ],
        next_absence=None if named.next_absence is None else absence_response(named.next_absence),
        absence_count=named.absence_count,
    )


@router.get("", response_model=list[TeacherResponse], operation_id="list_teachers")
def list_teachers(
    establishment: Active, service: Service, include_archived: bool = False
) -> list[TeacherResponse]:
    """Professeurs actifs (avec ``include_archived=true`` : archivés compris), en ordre
    alphabétique naturel par NOM puis prénom."""
    return [
        _response(named)
        for named in service.list(establishment.id, include_archived=include_archived)
    ]


@router.post(
    "",
    status_code=201,
    response_model=TeacherResponse,
    operation_id="create_teacher",
    responses={422: {"model": ErrorResponse}},
)
def create_teacher(
    body: TeacherRequest, establishment: Active, service: Service
) -> TeacherResponse:
    try:
        return _response(service.create(establishment.id, body.as_input()))
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None


@router.put(
    "/{teacher_id}",
    response_model=TeacherResponse,
    operation_id="replace_teacher",
    responses={422: {"model": ErrorResponse}},
)
def replace_teacher(
    teacher_id: int, body: TeacherRequest, establishment: Active, service: Service
) -> TeacherResponse:
    try:
        return _response(service.replace(establishment.id, teacher_id, body.as_input()))
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except TeacherNotFoundError:
        raise _not_found() from None


@router.put(
    "/{teacher_id}/unavailability",
    response_model=TeacherResponse,
    operation_id="replace_teacher_unavailability",
    responses={422: {"model": ErrorResponse}},
)
def replace_teacher_unavailability(
    teacher_id: int, body: UnavailabilityRequest, establishment: Active, service: Service
) -> TeacherResponse:
    """Remplace toutes les indisponibilités récurrentes d'un professeur actif ; renvoie le
    professeur à jour. Professeur archivé : ``404 RESSOURCE_INTROUVABLE``."""
    try:
        return _response(
            service.replace_unavailability(establishment.id, teacher_id, body.as_input())
        )
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except TeacherNotFoundError:
        raise _not_found() from None


def _set_archived(
    service: TeacherService, establishment_id: int, teacher_id: int, archived: bool
) -> TeacherResponse:
    try:
        return _response(service.set_archived(establishment_id, teacher_id, archived))
    except TeacherNotFoundError:
        raise _not_found() from None


@router.post("/{teacher_id}/archive", response_model=TeacherResponse, operation_id="archive_teacher")
def archive_teacher(teacher_id: int, establishment: Active, service: Service) -> TeacherResponse:
    """Archive le professeur (jamais supprimé) ; sans effet s'il l'est déjà."""
    return _set_archived(service, establishment.id, teacher_id, True)


@router.post(
    "/{teacher_id}/unarchive", response_model=TeacherResponse, operation_id="unarchive_teacher"
)
def unarchive_teacher(
    teacher_id: int, establishment: Active, service: Service
) -> TeacherResponse:
    """Réactive un professeur archivé ; sans effet s'il est actif."""
    return _set_archived(service, establishment.id, teacher_id, False)


@router.post(
    "/{teacher_id}/restore",
    status_code=204,
    operation_id="restore_teacher",
    responses={422: {"model": ErrorResponse}},
)
def restore_teacher(
    teacher_id: int, body: RestoreTeacherRequest, establishment: Active, service: Service
) -> Response:
    try:
        service.restore(
            establishment.id,
            teacher_id,
            body.expected.as_input(),
            None if body.previous is None else body.previous.as_input(),
        )
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except TeacherNotFoundError:
        raise _not_found() from None
    return Response(status_code=204)
