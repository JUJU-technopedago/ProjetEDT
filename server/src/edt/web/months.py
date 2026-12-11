"""Mois de planification de l'établissement actif (story 3.1).

Routes sous ``/api/establishments/{establishment_id}/planning-months``, toutes protégées par
``require_establishment`` (établissement inexistant ou non rattaché = ``404
ETABLISSEMENT_INTROUVABLE``). Un mois inconnu, mal formé ou d'un autre établissement =
``404 RESSOURCE_INTROUVABLE``.

- ``GET`` : liste des mois, du plus récent au plus ancien, et ce qui empêche d'en créer un
  (``create_blocked`` : ``CREATION_MOIS_IMPOSSIBLE {missing}``) ;
- ``POST /preview`` : sessions proposées pour un mois et des dates de début (fin, refus
  ``SESSION_HORS_MOIS``) et état des jours fériés de l'année ; rien n'est enregistré ;
- ``POST`` : création (``409 MOIS_DEJA_CREE``, ``422 CREATION_MOIS_IMPOSSIBLE``,
  ``AUCUNE_SESSION``, ``SESSION_HORS_MOIS``, ``JOURS_FERIES_NON_CHARGES``) ;
- ``GET /{month}`` : en-tête, sessions, onglets et raison de « Générer le planning ».

Le statut d'un mois est calculé par le serveur, jamais stocké. Dates ISO, minutes entières.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, StrictBool, StrictInt, StrictStr

from edt.application.months import (
    CourseTypeNotFoundError,
    EstablishmentRuleError,
    MonthExistsError,
    MonthNotFoundError,
    MonthService,
    MonthView,
)
from edt.domain.codes import Code
from edt.domain.months import month_status
from edt.domain.ports import Establishment, MonthSession, PlanningMonth
from edt.web.errors import ApiError, ErrorResponse
from edt.web.establishments import require_establishment

router = APIRouter(
    prefix="/establishments/{establishment_id}/planning-months",
    tags=["planning-months"],
    responses={404: {"model": ErrorResponse}},
)


def get_month_service(request: Request) -> MonthService:
    return request.app.state.month_service


Active = Annotated[Establishment, Depends(require_establishment)]
Service = Annotated[MonthService, Depends(get_month_service)]

MonthStatus = Literal["preparing"]
MonthTabName = Literal["groupes", "professeurs-du-mois", "feries-et-rattrapages", "planning"]
MonthTabState = Literal["todo", "done", "warning", "blocking"]
MissingPrerequisite = Literal["rooms", "course_types", "teachers"]


def _rule_error(exc: EstablishmentRuleError) -> ApiError:
    return ApiError(422, exc.code, exc.params)


def _not_found() -> ApiError:
    return ApiError(404, Code.RESSOURCE_INTROUVABLE)


class CodeMessage(BaseModel):
    """Message ``{code, params}`` du catalogue."""

    code: str
    params: dict[str, Any] = Field(default_factory=dict)


class CreateBlocked(BaseModel):
    """« Créer un mois » désactivé : ``CREATION_MOIS_IMPOSSIBLE`` et ce qui manque."""

    code: str
    missing: list[MissingPrerequisite]


class MonthListItem(BaseModel):
    month: str
    status: MonthStatus
    session_count: int


class MonthListResponse(BaseModel):
    """Mois du plus récent au plus ancien ; ``create_blocked`` nul si la création est permise."""

    months: list[MonthListItem]
    create_blocked: CreateBlocked | None


class SessionStart(BaseModel):
    """Date de début demandée pour un type de cours (absente : début par défaut)."""

    course_type_id: StrictInt
    start_date: date | None = None


class PreviewRequest(BaseModel):
    month: StrictStr
    starts: list[SessionStart] = Field(default_factory=list)


class SessionPreviewResponse(BaseModel):
    """Session proposée pour un type de cours ; ``error`` : ``SESSION_HORS_MOIS``."""

    course_type_id: int
    name: str
    weekdays: list[int]
    start_minute: int
    end_minute: int
    session_weeks: int
    start_date: date
    end_date: date
    error: CodeMessage | None


class HolidayStateResponse(BaseModel):
    """Jours fériés de l'année du mois : pays réglé, année déjà chargée."""

    year: int
    country_set: bool
    loaded: bool


class PreviewResponse(BaseModel):
    month: str
    exists: bool
    sessions: list[SessionPreviewResponse]
    holidays: HolidayStateResponse


class CreateMonthRequest(BaseModel):
    """Mois ``AAAA-MM``, une session par type de cours coché ; ``manual_holidays`` : « Je
    saisirai les jours fériés à la main » (année non chargée)."""

    month: StrictStr
    sessions: list[SessionStart]
    manual_holidays: StrictBool = False


class MonthSessionResponse(BaseModel):
    """Session figée à la création ; ``course_type_id`` nul si le type a été supprimé."""

    id: int
    course_type_id: int | None
    name: str
    weekdays: list[int]
    start_minute: int
    end_minute: int
    session_weeks: int
    planned_minutes: int
    start_date: date
    end_date: date


class MonthTabResponse(BaseModel):
    tab: MonthTabName
    state: MonthTabState
    summary: CodeMessage


class GenerateBlockedResponse(BaseModel):
    """Raison qui désactive « Générer le planning », et l'onglet à compléter."""

    code: str
    params: dict[str, Any] = Field(default_factory=dict)
    tab: MonthTabName


class MonthResponse(BaseModel):
    month: str
    status: MonthStatus
    manual_holidays: bool
    sessions: list[MonthSessionResponse]
    tabs: list[MonthTabResponse]
    generate_blocked: GenerateBlockedResponse | None


def _session(session: MonthSession) -> MonthSessionResponse:
    return MonthSessionResponse(
        id=session.id,
        course_type_id=session.course_type_id,
        name=session.name,
        weekdays=list(session.weekdays),
        start_minute=session.start_minute,
        end_minute=session.end_minute,
        session_weeks=session.session_weeks,
        planned_minutes=session.planned_minutes,
        start_date=session.start_date,
        end_date=session.end_date,
    )


def _month(view: MonthView) -> MonthResponse:
    found: PlanningMonth = view.month
    blocked = view.generate_blocked
    return MonthResponse.model_validate(
        {
            "month": str(found.month),
            "status": view.status,
            "manual_holidays": found.manual_holidays,
            "sessions": [_session(session) for session in found.sessions],
            "tabs": [
                {
                    "tab": tab.tab,
                    "state": tab.state,
                    "summary": {"code": tab.summary_code.value, "params": tab.summary_params},
                }
                for tab in view.tabs
            ],
            "generate_blocked": None
            if blocked is None
            else {"code": blocked.code.value, "params": blocked.params, "tab": blocked.tab},
        }
    )


@router.get("", response_model=MonthListResponse, operation_id="list_planning_months")
def list_months(establishment: Active, service: Service) -> MonthListResponse:
    missing = service.missing(establishment.id)
    return MonthListResponse.model_validate(
        {
            "months": [
                {
                    "month": str(item.month),
                    "status": month_status(),
                    "session_count": item.session_count,
                }
                for item in service.list(establishment.id)
            ],
            "create_blocked": {"code": Code.CREATION_MOIS_IMPOSSIBLE.value, "missing": missing}
            if missing
            else None,
        }
    )


@router.post(
    "/preview",
    response_model=PreviewResponse,
    operation_id="preview_planning_month",
    responses={422: {"model": ErrorResponse}},
)
def preview_month(
    body: PreviewRequest, establishment: Active, service: Service
) -> PreviewResponse:
    """Sessions proposées pour chaque type de cours ; rien n'est enregistré."""
    starts = {item.course_type_id: item.start_date for item in body.starts if item.start_date}
    try:
        result = service.preview(establishment, body.month, starts)
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    return PreviewResponse(
        month=str(result.month),
        exists=result.exists,
        sessions=[
            SessionPreviewResponse(
                course_type_id=item.course_type.id,
                name=item.course_type.name,
                weekdays=list(item.course_type.weekdays),
                start_minute=item.course_type.start_minute,
                end_minute=item.course_type.end_minute,
                session_weeks=item.course_type.session_weeks,
                start_date=item.start_date,
                end_date=item.end_date,
                error=None
                if item.error is None
                else CodeMessage(code=item.error.code.value, params=item.error.params),
            )
            for item in result.sessions
        ],
        holidays=HolidayStateResponse(
            year=result.holidays.year,
            country_set=result.holidays.country_set,
            loaded=result.holidays.loaded,
        ),
    )


@router.post(
    "",
    status_code=201,
    response_model=MonthResponse,
    operation_id="create_planning_month",
    responses={409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def create_month(
    body: CreateMonthRequest, establishment: Active, service: Service
) -> MonthResponse:
    try:
        created = service.create(
            establishment,
            body.month,
            [(item.course_type_id, item.start_date) for item in body.sessions],
            manual_holidays=body.manual_holidays,
        )
    except EstablishmentRuleError as exc:
        raise _rule_error(exc) from None
    except MonthExistsError:
        raise ApiError(409, Code.MOIS_DEJA_CREE, {"month": body.month}) from None
    except CourseTypeNotFoundError:
        raise _not_found() from None
    return _month(service.view_of(created))


@router.get("/{month}", response_model=MonthResponse, operation_id="get_planning_month")
def get_month(month: str, establishment: Active, service: Service) -> MonthResponse:
    try:
        return _month(service.get(establishment.id, month))
    except MonthNotFoundError:
        raise _not_found() from None
