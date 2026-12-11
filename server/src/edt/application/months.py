"""Cas d'usage des mois de planification de l'établissement actif (story 3.1).

L'appartenance du compte à l'établissement est vérifiée avant (``require_establishment``).
La création lit les valeurs habituelles de l'établissement juste avant d'écrire, puis le
dépôt écrit le mois et toute sa copie en une transaction (AD-18) en revérifiant l'unicité du
mois. Ensuite, le mois n'est plus lu que dans ses propres tables.

Aucun chargement de jours fériés ici (aucun appel réseau) : une année jamais chargée refuse
la création (``JOURS_FERIES_NON_CHARGES``), sauf confirmation d'une saisie à la main.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError, TabStatus
from edt.domain.holidays import effective
from edt.domain.months import (
    GenerateBlocked,
    Month,
    MonthHolidaySnapshot,
    MonthSnapshot,
    MonthTeacherSnapshot,
    SessionSnapshot,
    default_start,
    generate_blocked,
    missing_prerequisites,
    month_status,
    month_tabs,
    out_of_month,
    parse_month,
    session_end,
    session_out_of_month,
    validate_month,
)
from edt.domain.ports import (
    Clock,
    CourseType,
    CourseTypeNotFoundError,
    CourseTypeRepository,
    Establishment,
    HolidayRepository,
    MonthExistsError,
    MonthRepository,
    MonthSummary,
    PlanningMonth,
    RoomRepository,
    TeacherRepository,
)
from edt.domain.text import natural_key

__all__ = [
    "CourseTypeNotFoundError",
    "EstablishmentRuleError",
    "MonthExistsError",
    "MonthNotFoundError",
    "MonthService",
]


class MonthNotFoundError(Exception):
    """Mois inconnu, mal formé, ou d'un autre établissement (même refus)."""


@dataclass(frozen=True, slots=True)
class HolidayState:
    """Jours fériés de l'année du mois : pays réglé, année chargée pour le pays et la zone."""

    year: int
    country_set: bool
    loaded: bool


@dataclass(frozen=True, slots=True)
class SessionPreview:
    """Session proposée pour un type de cours : début (demandé ou par défaut), fin, refus."""

    course_type: CourseType
    start_date: date
    end_date: date
    error: EstablishmentRuleError | None


@dataclass(frozen=True, slots=True)
class MonthPreview:
    month: Month
    exists: bool
    sessions: list[SessionPreview]
    holidays: HolidayState


@dataclass(frozen=True, slots=True)
class MonthView:
    """Page d'un mois : statut, onglets et raison de « Générer le planning », calculés."""

    month: PlanningMonth
    status: str
    tabs: list[TabStatus]
    generate_blocked: GenerateBlocked | None


def _session(month: Month, course_type: CourseType, start: date | None) -> SessionPreview:
    first = default_start(month, course_type.weekdays) if start is None else start
    end = session_end(first, course_type.weekdays, course_type.session_weeks)
    error = (
        session_out_of_month(course_type.name, end) if out_of_month(month, first, end) else None
    )
    return SessionPreview(course_type, first, end, error)


class MonthService:
    def __init__(
        self,
        months: MonthRepository,
        rooms: RoomRepository,
        course_types: CourseTypeRepository,
        teachers: TeacherRepository,
        holidays: HolidayRepository,
        clock: Clock,
    ) -> None:
        self._months = months
        self._rooms = rooms
        self._course_types = course_types
        self._teachers = teachers
        self._holidays = holidays
        self._clock = clock

    def missing(self, establishment_id: int) -> tuple[str, ...]:
        """Ce qui manque pour créer un mois (vide : « Créer un mois » est permis)."""
        return missing_prerequisites(
            room_count=self._rooms.count(establishment_id),
            course_type_count=self._course_types.count(establishment_id),
            teacher_count=self._teachers.count_active(establishment_id),
        )

    def list(self, establishment_id: int) -> list[MonthSummary]:
        return self._months.list(establishment_id)

    def _course_types_sorted(self, establishment_id: int) -> list[CourseType]:
        return sorted(
            self._course_types.list(establishment_id),
            key=lambda c: (natural_key(c.name), c.id),
        )

    def _holiday_state(self, establishment: Establishment, year: int) -> HolidayState:
        if establishment.country_code is None:
            return HolidayState(year, country_set=False, loaded=False)
        load = self._holidays.get_load(
            establishment.id, establishment.country_code, establishment.holiday_zone, year
        )
        return HolidayState(year, country_set=True, loaded=load is not None)

    def preview(
        self, establishment: Establishment, month_text: object, starts: Mapping[int, date]
    ) -> MonthPreview:
        """Sessions proposées pour chaque type de cours ; rien n'est enregistré."""
        month = validate_month(month_text)
        return MonthPreview(
            month=month,
            exists=self._months.exists(establishment.id, month),
            sessions=[
                _session(month, course_type, starts.get(course_type.id))
                for course_type in self._course_types_sorted(establishment.id)
            ],
            holidays=self._holiday_state(establishment, month.year),
        )

    def _holidays_of(
        self, establishment: Establishment, month: Month, manual: bool
    ) -> tuple[bool, tuple[MonthHolidaySnapshot, ...]]:
        """``(saisie à la main confirmée, jours effectifs du mois)`` ; sans chargement de
        l'année, seuls les ajouts à la main de l'année comptent, et seulement si ``manual``."""
        year = month.year
        country = establishment.country_code
        if country is None:
            if not manual:
                raise EstablishmentRuleError(
                    Code.JOURS_FERIES_NON_CHARGES, {"year": year, "country_set": False}
                )
            return True, ()
        load = self._holidays.get_load(establishment.id, country, establishment.holiday_zone, year)
        if load is None and not manual:
            raise EstablishmentRuleError(
                Code.JOURS_FERIES_NON_CHARGES, {"year": year, "country_set": True}
            )
        overrides = self._holidays.list_overrides(
            establishment.id, country, establishment.holiday_zone, year
        )
        entries = effective(year, load, overrides)
        return load is None, tuple(
            MonthHolidaySnapshot(entry.date, entry.name, entry.kind)
            for entry in entries
            if month.contains(entry.date)
        )

    def create(
        self,
        establishment: Establishment,
        month_text: object,
        sessions: Sequence[tuple[int, date | None]],
        *,
        manual_holidays: bool = False,
    ) -> PlanningMonth:
        """Crée le mois et copie les valeurs habituelles. Lève
        :class:`EstablishmentRuleError` (422), :class:`MonthExistsError` (409) ou
        :class:`CourseTypeNotFoundError` (404) ; rien n'est écrit en cas de refus."""
        eid = establishment.id
        month = validate_month(month_text)
        missing = self.missing(eid)
        if missing:
            raise EstablishmentRuleError(Code.CREATION_MOIS_IMPOSSIBLE, {"missing": list(missing)})
        if self._months.exists(eid, month):
            raise MonthExistsError(str(month))
        if not sessions:
            raise EstablishmentRuleError(Code.AUCUNE_SESSION)
        ids = [course_type_id for course_type_id, _ in sessions]
        if len(set(ids)) != len(ids):
            raise EstablishmentRuleError(Code.REQUETE_INVALIDE, {"field": "sessions"})
        course_types = {c.id: c for c in self._course_types.list(eid)}
        previews: list[SessionPreview] = []
        for course_type_id, start in sessions:
            course_type = course_types.get(course_type_id)
            if course_type is None:
                raise CourseTypeNotFoundError(course_type_id)
            previews.append(_session(month, course_type, start))
        for preview in previews:
            if preview.error is not None:
                raise preview.error
        manual, holidays = self._holidays_of(establishment, month, manual_holidays)
        teachers = tuple(
            MonthTeacherSnapshot(
                teacher_id=teacher.id,
                present=True,
                allowed_levels=teacher.allowed_levels,
                preferred_levels=teacher.preferred_levels,
                planned_minutes=teacher.planned_minutes,
                unavailability=teacher.weekly_unavailability,
            )
            for teacher in sorted(self._teachers.list(eid), key=lambda t: t.id)
            if not teacher.archived
        )
        previews.sort(key=lambda p: (natural_key(p.course_type.name), p.course_type.id))
        snapshot = MonthSnapshot(
            month=month,
            overtime_threshold_pct=establishment.overtime_threshold_pct,
            manual_holidays=manual,
            sessions=tuple(
                SessionSnapshot(
                    course_type_id=p.course_type.id,
                    name=p.course_type.name,
                    weekdays=p.course_type.weekdays,
                    start_minute=p.course_type.start_minute,
                    end_minute=p.course_type.end_minute,
                    session_weeks=p.course_type.session_weeks,
                    planned_minutes=p.course_type.planned_minutes,
                    start_date=p.start_date,
                    end_date=p.end_date,
                )
                for p in previews
            ),
            teachers=teachers,
            holidays=holidays,
        )
        return self._months.create(eid, snapshot, self._clock.now())

    def get(self, establishment_id: int, month_text: str) -> MonthView:
        """Lève :class:`MonthNotFoundError` (mois mal formé, inconnu, ou d'un autre
        établissement)."""
        month = parse_month(month_text)
        found = None if month is None else self._months.get(establishment_id, month)
        if found is None:
            raise MonthNotFoundError(month_text)
        return self.view_of(found)

    @staticmethod
    def view_of(found: PlanningMonth) -> MonthView:
        """Statut, onglets et raison de « Générer », calculés à partir du seul mois."""
        return MonthView(
            month=found,
            status=month_status(),
            tabs=month_tabs(
                session_count=len(found.sessions),
                teacher_count=found.teacher_count,
                holiday_kinds=(h.kind for h in found.holidays),
            ),
            generate_blocked=generate_blocked(),
        )
