"""Règles des types de cours (story 2.3) : nom, jours, horaires fixes, durée de session,
volume par groupe, et cohérence du volume avec les horaires.

Temps en minutes entières (``540`` = 9 h), jours ISO (``1`` = lundi, ``6`` = samedi ; pas
de dimanche). Chaque refus porte ``params["field"]`` : le champ visé, pour afficher
l'erreur sous la bonne cellule. L'unicité du nom se juge sur :func:`course_type_name_key`
(casse et accents ignorés), comme pour les salles.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.text import fold

COURSE_TYPE_NAME_MAX_LENGTH = 40
WEEKDAY_MIN = 1
WEEKDAY_MAX = 6
MINUTES_PER_DAY = 24 * 60
SESSION_WEEKS_MIN = 1
SESSION_WEEKS_MAX = 52
PLANNED_MINUTES_MIN = 1
PLANNED_MINUTES_MAX = 60_000

FIELD_NAME = "name"
FIELD_WEEKDAYS = "weekdays"
FIELD_START = "start_minute"
FIELD_END = "end_minute"
FIELD_SESSION_WEEKS = "session_weeks"
FIELD_PLANNED = "planned_minutes"


@dataclass(frozen=True, slots=True)
class Schedule:
    """Jours (triés, sans doublon), horaires, durée de session et volume, validés."""

    weekdays: tuple[int, ...]
    start_minute: int
    end_minute: int
    session_weeks: int
    planned_minutes: int


@dataclass(frozen=True, slots=True)
class CourseTypeFields:
    """Type de cours validé (sans identifiant)."""

    name: str
    weekdays: tuple[int, ...]
    start_minute: int
    end_minute: int
    session_weeks: int
    planned_minutes: int


@dataclass(frozen=True, slots=True)
class Coherence:
    """Résultat ``{code, params}`` du contrôle volume/horaires ; jamais bloquant."""

    code: Code
    params: dict[str, Any]


def _refuse(code: Code, field: str, **params: Any) -> EstablishmentRuleError:
    return EstablishmentRuleError(code, {"field": field, **params})


def _whole(value: object, low: int, high: int) -> int | None:
    """Entier (``4.0`` accepté) dans ``[low, high]``, sinon ``None`` ; ``bool`` refusé."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    if isinstance(value, float):
        if not value.is_integer():
            return None
        value = int(value)
    return value if low <= value <= high else None


def clean_course_type_name(name: str) -> str:
    """Nom sans espaces autour ; refusé s'il est vide ou dépasse 40 caractères."""
    cleaned = name.strip()
    if not cleaned or len(cleaned) > COURSE_TYPE_NAME_MAX_LENGTH:
        raise _refuse(
            Code.NOM_TYPE_COURS_INVALIDE, FIELD_NAME, max_length=COURSE_TYPE_NAME_MAX_LENGTH
        )
    return cleaned


def course_type_name_key(cleaned_name: str) -> str:
    """Clé d'unicité du nom (déjà nettoyé) dans l'établissement."""
    return fold(cleaned_name)


def validate_schedule(
    weekdays: object,
    start_minute: object,
    end_minute: object,
    session_weeks: object,
    planned_minutes: object,
) -> Schedule:
    """Valide dans l'ordre des colonnes ; lève :class:`EstablishmentRuleError`."""
    if not isinstance(weekdays, list | tuple) or not weekdays:
        raise _refuse(Code.JOURS_COURS_VIDE, FIELD_WEEKDAYS)
    days = [_whole(day, WEEKDAY_MIN, WEEKDAY_MAX) for day in weekdays]
    if any(day is None for day in days):
        raise _refuse(Code.JOURS_COURS_INVALIDE, FIELD_WEEKDAYS)
    start = _whole(start_minute, 0, MINUTES_PER_DAY)
    if start is None:
        raise _refuse(Code.HORAIRE_COURS_INVALIDE, FIELD_START)
    end = _whole(end_minute, 0, MINUTES_PER_DAY)
    if end is None or end <= start:
        raise _refuse(Code.HORAIRE_COURS_INVALIDE, FIELD_END)
    weeks = _whole(session_weeks, SESSION_WEEKS_MIN, SESSION_WEEKS_MAX)
    if weeks is None:
        raise _refuse(
            Code.DUREE_SESSION_INVALIDE,
            FIELD_SESSION_WEEKS,
            min_weeks=SESSION_WEEKS_MIN,
            max_weeks=SESSION_WEEKS_MAX,
        )
    planned = _whole(planned_minutes, PLANNED_MINUTES_MIN, PLANNED_MINUTES_MAX)
    if planned is None:
        raise _refuse(
            Code.VOLUME_COURS_INVALIDE,
            FIELD_PLANNED,
            min_minutes=PLANNED_MINUTES_MIN,
            max_minutes=PLANNED_MINUTES_MAX,
        )
    return Schedule(
        weekdays=tuple(sorted({day for day in days if day is not None})),
        start_minute=start,
        end_minute=end,
        session_weeks=weeks,
        planned_minutes=planned,
    )


def validate_course_type(
    name: str,
    weekdays: object,
    start_minute: object,
    end_minute: object,
    session_weeks: object,
    planned_minutes: object,
) -> CourseTypeFields:
    """Type de cours saisi, validé dans l'ordre des colonnes ; lève
    :class:`EstablishmentRuleError` (avec ``params["field"]``)."""
    cleaned = clean_course_type_name(name)
    schedule = validate_schedule(
        weekdays, start_minute, end_minute, session_weeks, planned_minutes
    )
    return CourseTypeFields(
        name=cleaned,
        weekdays=schedule.weekdays,
        start_minute=schedule.start_minute,
        end_minute=schedule.end_minute,
        session_weeks=schedule.session_weeks,
        planned_minutes=schedule.planned_minutes,
    )


def possible_minutes(
    weekdays: tuple[int, ...], start_minute: int, end_minute: int, session_weeks: int
) -> int:
    """Minutes que les horaires offrent sur la session (sans jours fériés, qui relèvent du
    mois) : jours × (fin − début) × semaines."""
    return len(weekdays) * (end_minute - start_minute) * session_weeks


def coherence(schedule: Schedule | CourseTypeFields) -> Coherence:
    """``COHERENCE_OK`` si le volume prévu égale le possible, sinon l'avertissement
    ``VOLUME_INCOHERENT`` (jamais un refus)."""
    possible = possible_minutes(
        schedule.weekdays, schedule.start_minute, schedule.end_minute, schedule.session_weeks
    )
    if possible == schedule.planned_minutes:
        return Coherence(Code.COHERENCE_OK, {"planned_minutes": schedule.planned_minutes})
    return Coherence(
        Code.VOLUME_INCOHERENT,
        {"planned_minutes": schedule.planned_minutes, "possible_minutes": possible},
    )


def draft_coherence(
    weekdays: object,
    start_minute: object,
    end_minute: object,
    session_weeks: object,
    planned_minutes: object,
) -> Coherence | None:
    """Cohérence d'une ligne en cours de saisie ; ``None`` si le brouillon est incomplet ou
    invalide (rien à afficher)."""
    try:
        schedule = validate_schedule(
            weekdays, start_minute, end_minute, session_weeks, planned_minutes
        )
    except EstablishmentRuleError:
        return None
    return coherence(schedule)
