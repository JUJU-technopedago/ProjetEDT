"""Indisponibilités récurrentes d'un professeur (story 2.5).

Un professeur est disponible par défaut ; on saisit seulement les plages hebdomadaires où il
ne peut jamais enseigner. Une plage : jour ISO (1 = lundi … 6 = samedi), début et fin en
minutes entières depuis minuit, multiples du pas de saisie de l'établissement (30 min ou
1 h, story 2.9), entre 7 h et 22 h, fin après le début. Les plages saisies sont fusionnées
quand elles se touchent ou se recouvrent, puis triées par jour, puis par début.

Chaque refus est ``INDISPONIBILITE_INVALIDE`` avec ``params["field"]`` (champ fautif) et
``params["index"]`` (rang de la plage fautive dans la saisie, à partir de 0) et
``params["step_minutes"]`` (pas reçu).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError

GRID_START_MINUTE = 7 * 60
GRID_END_MINUTE = 22 * 60
FIRST_WEEKDAY = 1
LAST_WEEKDAY = 6

FIELD_UNAVAILABILITY = "weekly_unavailability"
FIELD_WEEKDAY = "weekday"
FIELD_START = "start_minute"
FIELD_END = "end_minute"


@dataclass(frozen=True, slots=True, order=True)
class UnavailabilitySlot:
    """Plage hebdomadaire d'indisponibilité ``[start_minute, end_minute)`` du jour ``weekday``."""

    weekday: int
    start_minute: int
    end_minute: int


def _refuse(field: str, index: int | None, step_minutes: int) -> EstablishmentRuleError:
    params: dict[str, Any] = {"field": field, "step_minutes": step_minutes}
    if index is not None:
        params["index"] = index
    return EstablishmentRuleError(Code.INDISPONIBILITE_INVALIDE, params)


def _whole(value: object) -> int | None:
    """Entier (``540.0`` accepté) ; ``None`` pour tout le reste, ``bool`` compris."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _minute(value: object, field: str, index: int, step_minutes: int) -> int:
    minute = _whole(value)
    if (
        minute is None
        or not GRID_START_MINUTE <= minute <= GRID_END_MINUTE
        or minute % step_minutes
    ):
        raise _refuse(field, index, step_minutes)
    return minute


def _slot(value: object, index: int, step_minutes: int) -> UnavailabilitySlot:
    if not isinstance(value, list | tuple) or len(value) != 3:
        raise _refuse(FIELD_UNAVAILABILITY, index, step_minutes)
    weekday_value, start_value, end_value = value
    weekday = _whole(weekday_value)
    if weekday is None or not FIRST_WEEKDAY <= weekday <= LAST_WEEKDAY:
        raise _refuse(FIELD_WEEKDAY, index, step_minutes)
    start = _minute(start_value, FIELD_START, index, step_minutes)
    end = _minute(end_value, FIELD_END, index, step_minutes)
    if end <= start:
        raise _refuse(FIELD_END, index, step_minutes)
    return UnavailabilitySlot(weekday, start, end)


def merge(slots: Iterable[UnavailabilitySlot]) -> tuple[UnavailabilitySlot, ...]:
    """Plages triées par jour puis début ; celles qui se touchent ou se recouvrent sont
    fusionnées."""
    merged: list[UnavailabilitySlot] = []
    for slot in sorted(slots):
        last = merged[-1] if merged else None
        same_day = last is not None and last.weekday == slot.weekday
        if last is not None and same_day and slot.start_minute <= last.end_minute:
            merged[-1] = UnavailabilitySlot(
                last.weekday, last.start_minute, max(last.end_minute, slot.end_minute)
            )
        else:
            merged.append(slot)
    return tuple(merged)


def aligned(slots: Iterable[UnavailabilitySlot], step_minutes: int) -> bool:
    """Vrai si toutes les plages commencent et finissent sur un multiple du pas."""
    return all(
        slot.start_minute % step_minutes == 0 and slot.end_minute % step_minutes == 0
        for slot in slots
    )


def validate_unavailability(value: object, step_minutes: int) -> tuple[UnavailabilitySlot, ...]:
    """Plages saisies ``(jour, début, fin)``, validées dans l'ordre selon le pas de saisie
    ``step_minutes`` de l'établissement, puis fusionnées et triées ; ``None`` = aucune.
    Lève :class:`EstablishmentRuleError`."""
    if value is None:
        return ()
    if not isinstance(value, list | tuple):
        raise _refuse(FIELD_UNAVAILABILITY, None, step_minutes)
    return merge(_slot(item, index, step_minutes) for index, item in enumerate(value))
