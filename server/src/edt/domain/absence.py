"""Absences datées d'un professeur (story 2.7).

Une absence est rattachée au professeur, jamais au mois : un intervalle semi-ouvert
``[start_date start_minute, end_date end_minute)`` en heure locale (AD-10). Journée entière :
``0 → 1440`` ; « Une période » du 3 au 14 mars : ``(03, 0) → (14, 1440)``. Une période à
cheval sur plusieurs mois ou années est une seule absence. Aucun motif, aucun type (NFR10).

Les heures saisies sont des multiples du pas de saisie de l'établissement (30 min ou 1 h,
story 2.9). Le début est dans ``[0, 1440)`` et la fin dans ``(0, 1440]`` : un même instant
n'a qu'une écriture (pas de ``(13, 1440)`` qui vaudrait ``(14, 0)``), la fin suit donc
strictement le début dans l'ordre (date, minute).

Chaque refus est ``ABSENCE_INVALIDE`` avec ``params["field"]`` (champ fautif) et, pour une
heure, ``params["step_minutes"]`` (pas reçu). Deux absences d'un même professeur ne se
recouvrent jamais (:func:`overlapping`) : une absence qui finit à 13 h et une autre qui
commence à 13 h ne se recouvrent pas.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError

DAY_MINUTES = 24 * 60
# Bornes des dates admises (celles des années de jours fériés).
FIRST_YEAR = 2000
LAST_YEAR = 2100

# Date ISO calendaire seule (``fromisoformat`` accepte aussi ``2027-W10-3``).
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

FIELD_START_DATE = "start_date"
FIELD_START_MINUTE = "start_minute"
FIELD_END_DATE = "end_date"
FIELD_END_MINUTE = "end_minute"


@dataclass(frozen=True, slots=True)
class Absence:
    """Absence ``[start_date start_minute, end_date end_minute)``, sans identifiant."""

    start_date: date
    start_minute: int
    end_date: date
    end_minute: int

    @property
    def start(self) -> int:
        """Début en minutes depuis l'origine du calendrier (comparaisons)."""
        return self.start_date.toordinal() * DAY_MINUTES + self.start_minute

    @property
    def end(self) -> int:
        """Fin (exclue) en minutes depuis l'origine du calendrier."""
        return self.end_date.toordinal() * DAY_MINUTES + self.end_minute


def _refuse(field: str, step_minutes: int | None = None) -> EstablishmentRuleError:
    params: dict[str, Any] = {"field": field}
    if step_minutes is not None:
        params["step_minutes"] = step_minutes
    return EstablishmentRuleError(Code.ABSENCE_INVALIDE, params)


def _whole(value: object) -> int | None:
    """Entier strict : ``None`` pour tout le reste, ``bool`` et décimaux compris."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _date(value: object, field: str) -> date:
    if isinstance(value, date):
        day = value
    elif isinstance(value, str) and ISO_DATE.fullmatch(value):
        try:
            day = date.fromisoformat(value)
        except ValueError:
            raise _refuse(field) from None
    else:
        raise _refuse(field)
    if not FIRST_YEAR <= day.year <= LAST_YEAR:
        raise _refuse(field)
    return day


def _minute(value: object, field: str, low: int, high: int, step_minutes: int) -> int:
    minute = _whole(value)
    if minute is None or not low <= minute <= high or minute % step_minutes:
        raise _refuse(field, step_minutes)
    return minute


def validate_absence(value: object, step_minutes: int) -> Absence:
    """Absence saisie ``(start_date, start_minute, end_date, end_minute)`` (dates ISO
    ``AAAA-MM-JJ``, minutes entières), validée dans l'ordre des champs selon le pas de
    saisie ``step_minutes`` de l'établissement. Lève :class:`EstablishmentRuleError`."""
    if not isinstance(value, list | tuple) or len(value) != 4:
        raise _refuse(FIELD_START_DATE)
    start_date_value, start_minute_value, end_date_value, end_minute_value = value
    start_date = _date(start_date_value, FIELD_START_DATE)
    start_minute = _minute(
        start_minute_value, FIELD_START_MINUTE, 0, DAY_MINUTES - step_minutes, step_minutes
    )
    end_date = _date(end_date_value, FIELD_END_DATE)
    end_minute = _minute(end_minute_value, FIELD_END_MINUTE, step_minutes, DAY_MINUTES, step_minutes)
    if end_date < start_date:
        raise _refuse(FIELD_END_DATE)
    if end_date == start_date and end_minute <= start_minute:
        raise _refuse(FIELD_END_MINUTE)
    return Absence(start_date, start_minute, end_date, end_minute)


def overlaps(first: Absence, second: Absence) -> bool:
    """Vrai si les deux intervalles semi-ouverts ont un instant en commun."""
    return first.start < second.end and second.start < first.end


def overlapping[K](absences: Iterable[tuple[K, Absence]], candidate: Absence) -> K | None:
    """Clé de la première absence (dans l'ordre chronologique) qui recouvre ``candidate`` ;
    ``None`` s'il n'y en a pas. L'appelant retire lui-même l'absence modifiée."""
    hits = [(key, absence) for key, absence in absences if overlaps(absence, candidate)]
    if not hits:
        return None
    return min(hits, key=lambda hit: sort_key(hit[1]))[0]


def aligned(absence: Absence, step_minutes: int) -> bool:
    """Vrai si l'absence commence et finit sur un multiple du pas."""
    return absence.start_minute % step_minutes == 0 and absence.end_minute % step_minutes == 0


def absences_aligned(absences: Iterable[Absence], step_minutes: int) -> bool:
    """Vrai si toutes les absences sont sur le pas (contrôle du passage à 1 h)."""
    return all(aligned(absence, step_minutes) for absence in absences)


def sort_key(absence: Absence) -> tuple[int, int]:
    """Ordre chronologique (début, puis fin)."""
    return absence.start, absence.end
