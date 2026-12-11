"""Mois de planification (story 3.1) : règles pures du mois et de ses sessions.

Un mois est un mois civil ``AAAA-MM``, un seul par établissement. À sa création, les
valeurs habituelles de l'établissement sont copiées dans des tables propres au mois (AD-18)
: le mois ne bouge plus quand l'établissement change.

Une **session** est un type de cours coché, au plus une par type et par mois :

- **date de début** (décision 2A du 2026-12-11) : par défaut, le premier jour du mois dont
  le jour de semaine figure dans les horaires du type (un férié ne la déplace pas). Elle
  reste modifiable : n'importe quel jour du mois est accepté, les cours commencent au
  premier jour prévu à partir de cette date ;
- **date de fin** (décision 1B) : le dernier jour de cours de la fenêtre
  ``[début, début + 7·N − 1]`` (N = durée de session en semaines), en lecture seule ;
- une session dont le début ou la fin sort du mois est refusée (``SESSION_HORS_MOIS``).

Le **statut** du mois et l'état de ses onglets sont calculés ici, jamais stockés.
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from edt.domain.codes import Code
from edt.domain.establishment import (
    STATE_DONE,
    STATE_TODO,
    EstablishmentRuleError,
    TabStatus,
)
from edt.domain.holidays import KIND_HOLIDAY
from edt.domain.unavailability import UnavailabilitySlot

_MONTH = re.compile(r"^(\d{4})-(\d{2})$")
MONTH_YEAR_MIN = 2000
MONTH_YEAR_MAX = 2100

# Prérequis de « Créer un mois » (``CREATION_MOIS_IMPOSSIBLE {missing}``).
MISSING_ROOMS = "rooms"
MISSING_COURSE_TYPES = "course_types"
MISSING_TEACHERS = "teachers"

# Statut du mois, calculé (jamais stocké).
STATUS_PREPARING = "preparing"

# Onglets de la page d'un mois (dans l'URL : ``?onglet=…``).
TAB_GROUPS = "groupes"
TAB_TEACHERS = "professeurs-du-mois"
TAB_HOLIDAYS = "feries-et-rattrapages"
TAB_PLANNING = "planning"
MONTH_TABS: tuple[str, ...] = (TAB_GROUPS, TAB_TEACHERS, TAB_HOLIDAYS, TAB_PLANNING)


@dataclass(frozen=True, slots=True, order=True)
class Month:
    """Mois civil ; ``str()`` donne ``AAAA-MM``."""

    year: int
    month: int

    def __str__(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"

    @property
    def first_day(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def last_day(self) -> date:
        return date(self.year, self.month, calendar.monthrange(self.year, self.month)[1])

    def contains(self, day: date) -> bool:
        return (day.year, day.month) == (self.year, self.month)


def parse_month(value: object) -> Month | None:
    """``AAAA-MM`` (années 2000 à 2100), sinon ``None``."""
    if not isinstance(value, str):
        return None
    match = _MONTH.match(value)
    if match is None:
        return None
    year, month = int(match[1]), int(match[2])
    if not (MONTH_YEAR_MIN <= year <= MONTH_YEAR_MAX and 1 <= month <= 12):
        return None
    return Month(year, month)


def validate_month(value: object) -> Month:
    """Mois saisi ; lève :class:`EstablishmentRuleError` ``MOIS_INVALIDE``."""
    month = parse_month(value)
    if month is None:
        raise EstablishmentRuleError(
            Code.MOIS_INVALIDE,
            {"field": "month", "min_year": MONTH_YEAR_MIN, "max_year": MONTH_YEAR_MAX},
        )
    return month


def default_start(month: Month, weekdays: Iterable[int]) -> date:
    """Premier jour du mois dont le jour ISO figure dans ``weekdays`` (non vide)."""
    days = set(weekdays)
    day = month.first_day
    # Tout jour de semaine revient dans les 7 premiers jours du mois.
    for _ in range(7):
        if day.isoweekday() in days:
            return day
        day += timedelta(days=1)
    raise ValueError("aucun jour de cours")


def session_end(start: date, weekdays: Iterable[int], session_weeks: int) -> date:
    """Dernier jour de cours de la fenêtre ``[start, start + 7·N − 1]`` (``weekdays`` non
    vide, ``session_weeks`` ≥ 1 : la fenêtre couvre au moins une semaine entière)."""
    days = set(weekdays)
    day = start + timedelta(days=7 * session_weeks - 1)
    while day >= start:
        if day.isoweekday() in days:
            return day
        day -= timedelta(days=1)
    raise ValueError("aucun jour de cours")


def out_of_month(month: Month, start: date, end: date) -> bool:
    """La session sort du mois : son début ou sa fin n'y tombe pas."""
    return not (month.contains(start) and month.contains(end))


def session_out_of_month(name: str, end: date) -> EstablishmentRuleError:
    return EstablishmentRuleError(
        Code.SESSION_HORS_MOIS, {"course_type": name, "end_date": end.isoformat()}
    )


def missing_prerequisites(
    *, room_count: int, course_type_count: int, teacher_count: int
) -> tuple[str, ...]:
    """Ce qui manque pour créer un mois : une salle, un type de cours, un professeur actif."""
    missing: list[str] = []
    if room_count == 0:
        missing.append(MISSING_ROOMS)
    if course_type_count == 0:
        missing.append(MISSING_COURSE_TYPES)
    if teacher_count == 0:
        missing.append(MISSING_TEACHERS)
    return tuple(missing)


# --- Instantané copié à la création (AD-18) ----------------------------------------------


@dataclass(frozen=True, slots=True)
class SessionSnapshot:
    """Session figée : nom et horaires de son type de cours au moment de la création."""

    course_type_id: int | None
    name: str
    weekdays: tuple[int, ...]
    start_minute: int
    end_minute: int
    session_weeks: int
    planned_minutes: int
    start_date: date
    end_date: date


@dataclass(frozen=True, slots=True)
class MonthTeacherSnapshot:
    """Professeur actif copié dans le mois : présent, niveaux, volume, indisponibilités."""

    teacher_id: int
    present: bool
    allowed_levels: tuple[str, ...]
    preferred_levels: tuple[str, ...]
    planned_minutes: int
    unavailability: tuple[UnavailabilitySlot, ...]


@dataclass(frozen=True, slots=True)
class MonthHolidaySnapshot:
    """Jour férié ou jour travaillé exceptionnel effectif tombé dans le mois."""

    date: date
    name: str
    kind: str


@dataclass(frozen=True, slots=True)
class MonthSnapshot:
    """Tout ce que la création écrit, en une transaction. ``manual_holidays`` : la création
    a été confirmée sans chargement des jours fériés de l'année (saisie à la main)."""

    month: Month
    overtime_threshold_pct: int
    manual_holidays: bool
    sessions: tuple[SessionSnapshot, ...]
    teachers: tuple[MonthTeacherSnapshot, ...]
    holidays: tuple[MonthHolidaySnapshot, ...]


# --- Statut et onglets -------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class GenerateBlocked:
    """Raison qui désactive « Générer le planning », et l'onglet à compléter."""

    code: Code
    params: dict[str, Any]
    tab: str


def month_status() -> str:
    """Statut du mois ; seul « En préparation » existe tant qu'aucune génération n'a eu lieu."""
    return STATUS_PREPARING


def month_tabs(
    *, session_count: int, teacher_count: int, holiday_kinds: Iterable[str]
) -> list[TabStatus]:
    """État des quatre onglets d'un mois (story 3.1 : aucun groupe, rien de généré)."""
    holidays = sum(1 for kind in holiday_kinds if kind == KIND_HOLIDAY)
    holiday_summary = (
        (Code.ONGLET_MOIS_FERIES, {"count": holidays})
        if holidays
        else (Code.ONGLET_MOIS_AUCUN_FERIE, {})
    )
    return [
        TabStatus(TAB_GROUPS, STATE_TODO, Code.ONGLET_MOIS_SESSIONS, {"count": session_count}),
        TabStatus(
            TAB_TEACHERS, STATE_DONE, Code.ONGLET_PROFESSEURS_FAIT, {"count": teacher_count}
        ),
        TabStatus(TAB_HOLIDAYS, STATE_DONE, *holiday_summary),
        TabStatus(TAB_PLANNING, STATE_TODO, Code.ONGLET_MOIS_NON_GENERE, {}),
    ]


def generate_blocked() -> GenerateBlocked:
    """Story 3.1 : aucun groupe n'existe encore, chaque session en attend."""
    return GenerateBlocked(Code.GENERATION_GROUPES_MANQUANTS, {}, TAB_GROUPS)
