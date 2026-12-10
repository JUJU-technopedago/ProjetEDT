"""Jours fériés de l'établissement actif (story 2.6).

Routes sous ``/api/establishments/{establishment_id}/holidays``, toutes protégées par
``require_establishment`` (établissement inexistant ou non rattaché = ``404
ETABLISSEMENT_INTROUVABLE``). Chaque route renvoie la liste effective de l'année concernée.

- ``GET ?year=`` : liste effective ; l'année est chargée depuis la source à sa première
  ouverture (une seule fois par pays, zone et année).
- ``POST /reload?year=`` : « Recharger depuis la source » ; les corrections sont gardées.
- ``POST /manual`` : ajout à la main d'« Un jour » ou d'« Une période ».
- ``PUT|DELETE /manual/{day}`` : renommer, déplacer ou retirer un ajout à la main.
- ``PUT|DELETE /source/{day}`` et ``POST /source/{day}/confirm`` : corriger (nom ou jour),
  supprimer ou confirmer une date de la source, désignée par sa date d'origine.
- ``POST /source/{day}/shift`` : « Décaler d'un jour » tout le bloc « à confirmer » de ``day``.
- ``DELETE /source/{day}/override`` : « Rétablir » ou « Revenir à la source ».

Les corrections sont celles du pays et de la zone actuels de l'établissement.

Sans pays réglé : ``409 PAYS_NON_REGLE``. Date inconnue : ``404 RESSOURCE_INTROUVABLE``.
Jour déjà pris par un autre jour férié ou jour travaillé : ``409 DATE_FERIE_OCCUPEE``.

Story 2.10 : chaque entrée porte sa sorte (``kind``) : jour férié (``holiday``) ou jour
travaillé exceptionnel (``workday``, nom vide possible). Un jour porte au plus une entrée,
toutes sortes confondues.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, StrictStr

from edt.application.holidays import (
    CountryNotSetError,
    DateTakenError,
    EstablishmentRuleError,
    HolidayNotFoundError,
    HolidayService,
    HolidayYear,
)
from edt.domain.codes import Code
from edt.domain.holidays import (
    FIELD_DATE,
    KIND_WORKDAY,
    SOURCE_PYTHON_HOLIDAYS,
    EffectiveHoliday,
)
from edt.domain.ports import Establishment
from edt.web.errors import ApiError, ErrorResponse
from edt.web.establishments import require_establishment

router = APIRouter(
    prefix="/establishments/{establishment_id}/holidays",
    tags=["holidays"],
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)


def get_holiday_service(request: Request) -> HolidayService:
    return request.app.state.holiday_service


Active = Annotated[Establishment, Depends(require_establishment)]
Service = Annotated[HolidayService, Depends(get_holiday_service)]


class HolidayLoadResponse(BaseModel):
    """Chargement de l'année : ``source`` (« calendrier.api.gouv.fr », « python-holidays »…),
    ``official`` faux pour python-holidays, date de consultation (UTC) et source officielle
    injoignable (``failed_source``) quand les dates sont celles du repli."""

    source: str
    official: bool
    consulted_at: datetime
    failed_source: str | None


class HolidayResponse(BaseModel):
    """Jour férié effectif. ``key`` : date d'origine (de la source, ou de l'ajout à la main)
    à passer aux routes de correction ; ``corrected`` : mention « Corrigé » ;
    ``to_confirm`` : fête lunaire dont la date est estimée ; ``kind`` : jour férié ou jour
    travaillé exceptionnel (``name`` vide possible, jamais « à confirmer »)."""

    date: date
    name: str
    origin: Literal["source", "manual"]
    key: date
    corrected: bool
    to_confirm: bool
    kind: Literal["holiday", "workday"]


class DeletedHolidayResponse(BaseModel):
    """Date de la source supprimée (ligne grisée « Supprimé », bouton « Rétablir ») ;
    ``key`` (égale à ``date``) est à passer à ``DELETE /source/{day}/override``."""

    key: date
    name: str
    date: date
    kind: Literal["holiday", "workday"]


class HolidayYearResponse(BaseModel):
    """Liste effective d'une année, triée par date, dates de la source supprimées
    (``deleted``, hors de la liste effective) et dates à confirmer des 14 prochains jours
    (``reminders``, toutes années chargées confondues)."""

    year: int
    country_code: str
    holiday_zone: str | None
    load: HolidayLoadResponse
    holidays: list[HolidayResponse]
    deleted: list[DeletedHolidayResponse]
    reminders: list[HolidayResponse]


class HolidayAddRequest(BaseModel):
    """« Un jour » (``end_date`` nul) ou « Une période » (du … au …, bornes comprises) :
    jour férié (``kind`` par défaut, nom libre obligatoire) ou jour travaillé exceptionnel
    (nom facultatif)."""

    start_date: date
    end_date: date | None = None
    name: StrictStr | None
    kind: Literal["holiday", "workday"] = "holiday"


class HolidayUpdateRequest(BaseModel):
    """Nom et jour (dans la même année)."""

    name: StrictStr | None
    date: date


class HolidayShiftRequest(BaseModel):
    """« Décaler d'un jour » : la veille (``-1``) ou le lendemain (``1``)."""

    days: Literal[-1, 1]


def _holiday(holiday: EffectiveHoliday) -> HolidayResponse:
    return HolidayResponse(
        date=holiday.date,
        name=holiday.name,
        origin="manual" if holiday.origin == "manual" else "source",
        key=holiday.key,
        corrected=holiday.corrected,
        to_confirm=holiday.to_confirm,
        kind="workday" if holiday.kind == KIND_WORKDAY else "holiday",
    )


def _response(result: HolidayYear) -> HolidayYearResponse:
    load = result.load
    return HolidayYearResponse(
        year=result.year,
        country_code=load.country_code,
        holiday_zone=load.holiday_zone,
        load=HolidayLoadResponse(
            source=load.source,
            official=load.source != SOURCE_PYTHON_HOLIDAYS,
            consulted_at=load.consulted_at,
            failed_source=load.failed_source,
        ),
        holidays=[_holiday(h) for h in result.holidays],
        deleted=[
            DeletedHolidayResponse(
                key=d.key,
                name=d.name,
                date=d.date,
                kind="workday" if d.kind == KIND_WORKDAY else "holiday",
            )
            for d in result.deleted
        ],
        reminders=[_holiday(h) for h in result.reminders],
    )


def _run(action: Callable[[], HolidayYear]) -> HolidayYearResponse:
    try:
        return _response(action())
    except EstablishmentRuleError as exc:
        raise ApiError(422, exc.code, exc.params) from None
    except CountryNotSetError:
        raise ApiError(409, Code.PAYS_NON_REGLE) from None
    except DateTakenError as exc:
        raise ApiError(
            409, Code.DATE_FERIE_OCCUPEE, {"field": FIELD_DATE, "date": exc.day.isoformat()}
        ) from None
    except HolidayNotFoundError:
        raise ApiError(404, Code.RESSOURCE_INTROUVABLE) from None


@router.get("", response_model=HolidayYearResponse, operation_id="get_holidays")
def get_holidays(year: int, establishment: Active, service: Service) -> HolidayYearResponse:
    """Liste effective de ``year`` ; chargée depuis la source à la première ouverture."""
    return _run(lambda: service.get_year(establishment, year))


@router.post("/reload", response_model=HolidayYearResponse, operation_id="reload_holidays")
def reload_holidays(year: int, establishment: Active, service: Service) -> HolidayYearResponse:
    """« Recharger depuis la source » : nouvelle consultation, corrections gardées."""
    return _run(lambda: service.reload(establishment, year))


@router.post("/manual", response_model=HolidayYearResponse, operation_id="add_holidays")
def add_holidays(
    body: HolidayAddRequest, establishment: Active, service: Service
) -> HolidayYearResponse:
    """Ajoute un jour ou une période à la main ; renvoie l'année du premier jour."""
    return _run(
        lambda: service.add(
            establishment, body.start_date, body.end_date, body.name, body.kind
        )
    )


@router.put(
    "/manual/{day}", response_model=HolidayYearResponse, operation_id="update_manual_holiday"
)
def update_manual_holiday(
    day: date, body: HolidayUpdateRequest, establishment: Active, service: Service
) -> HolidayYearResponse:
    return _run(lambda: service.update_manual(establishment, day, body.name, body.date))


@router.delete(
    "/manual/{day}", response_model=HolidayYearResponse, operation_id="delete_manual_holiday"
)
def delete_manual_holiday(
    day: date, establishment: Active, service: Service
) -> HolidayYearResponse:
    return _run(lambda: service.delete_manual(establishment, day))


@router.put(
    "/source/{day}", response_model=HolidayYearResponse, operation_id="correct_source_holiday"
)
def correct_source_holiday(
    day: date, body: HolidayUpdateRequest, establishment: Active, service: Service
) -> HolidayYearResponse:
    """Corrige le nom ou le jour d'une date de la source (désignée par sa date d'origine) ;
    la date corrigée est confirmée."""
    return _run(lambda: service.correct_source(establishment, day, body.name, body.date))


@router.delete(
    "/source/{day}", response_model=HolidayYearResponse, operation_id="delete_source_holiday"
)
def delete_source_holiday(
    day: date, establishment: Active, service: Service
) -> HolidayYearResponse:
    """Supprime une date de la source ; « Recharger » ne la rend pas."""
    return _run(lambda: service.delete_source(establishment, day))


@router.post(
    "/source/{day}/confirm",
    response_model=HolidayYearResponse,
    operation_id="confirm_source_holiday",
)
def confirm_source_holiday(
    day: date, establishment: Active, service: Service
) -> HolidayYearResponse:
    """Valide telle quelle une date « à confirmer »."""
    return _run(lambda: service.confirm_source(establishment, day))


@router.post(
    "/source/{day}/shift",
    response_model=HolidayYearResponse,
    operation_id="shift_source_holiday",
)
def shift_source_holiday(
    day: date, body: HolidayShiftRequest, establishment: Active, service: Service
) -> HolidayYearResponse:
    """« Décaler d'un jour » : tout le bloc de dates « à confirmer » consécutives qui
    contient ``day`` est déplacé et confirmé ensemble."""
    return _run(lambda: service.shift_source(establishment, day, body.days))


@router.delete(
    "/source/{day}/override",
    response_model=HolidayYearResponse,
    operation_id="revert_source_holiday",
)
def revert_source_holiday(
    day: date, establishment: Active, service: Service
) -> HolidayYearResponse:
    """« Rétablir » une date supprimée ou « Revenir à la source » une date corrigée : la
    correction est retirée (404 sans correction)."""
    return _run(lambda: service.revert_source(establishment, day))
