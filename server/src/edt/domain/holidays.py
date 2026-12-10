"""Jours fériés d'un établissement (story 2.6).

Une année est **chargée** une seule fois par (établissement, pays, zone, année) depuis une
source : la source officielle du pays quand il en a une (France, Japon), sinon
python-holidays, qui sert aussi de repli quand la source officielle est injoignable. Le
chargement garde la source et la date de consultation.

Les **corrections** sont stockées à part, indexées par date, et priment toujours :

- ``manual`` (ajout à la main) : un jour férié saisi, avec un nom libre ;
- sinon, une correction d'une date de la source, indexée par la date d'origine :
  ``delete`` (supprimée), ``correct`` (nom et/ou jour changés, donc confirmée),
  ``confirm`` (date « à confirmer » validée telle quelle).

Les corrections sont rangées sous le pays et la zone de l'établissement : changer de pays
repart d'une liste sans correction, revenir au pays d'avant retrouve les siennes.

La liste effective d'une année vient de la seule fonction :func:`effective`. À une même
date, un ajout à la main l'emporte sur une date corrigée, qui l'emporte sur une date de la
source. Une correction dont la date d'origine n'est plus dans le chargement est ignorée.
Les dates de la source supprimées (à rétablir) viennent de :func:`deleted`.

Story 2.10 : chaque entrée a une **sorte** (``kind``) : jour férié (``holiday``) ou jour
travaillé exceptionnel (``workday``, samedi ou dimanche travaillé en Chine…). Les deux sortes
partagent le calendrier : un jour porte au plus une entrée, de l'une ou l'autre sorte. Un
jour travaillé n'a pas forcément de nom (la source n'en donne pas) et n'est jamais « à
confirmer ». Une correction d'une date de la source hérite de sa sorte.

Règle de génération (epics 3–4, décision de Julien du 2026-12-10, option B) : un jour
travaillé tombé un jour sans cours habituel n'ajoute aucune séance d'office ; il est proposé
comme date candidate de rattrapage. Un jour travaillé qui a déjà des cours habituels les garde.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import Any

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError

# Sources (noms affichés tels quels : « Source : calendrier.api.gouv.fr, … »).
SOURCE_FRANCE = "calendrier.api.gouv.fr"
SOURCE_JAPAN = "www8.cao.go.jp"
SOURCE_PYTHON_HOLIDAYS = "python-holidays"

KIND_HOLIDAY = "holiday"
KIND_WORKDAY = "workday"
KINDS: tuple[str, ...] = (KIND_HOLIDAY, KIND_WORKDAY)

ORIGIN_SOURCE = "source"
ORIGIN_MANUAL = "manual"

ACTION_ADD = "add"
ACTION_DELETE = "delete"
ACTION_CORRECT = "correct"
ACTION_CONFIRM = "confirm"
SOURCE_ACTIONS: tuple[str, ...] = (ACTION_DELETE, ACTION_CORRECT, ACTION_CONFIRM)

HOLIDAY_NAME_MAX_LENGTH = 80
# Une période saisie couvre au plus une année.
PERIOD_MAX_DAYS = 366
# Le bandeau rappelle les dates à confirmer des 14 prochains jours.
REMINDER_DAYS = 14
# Années qu'on peut ouvrir (au-delà, ni les sources ni la saisie n'ont de sens).
YEAR_MIN = 2000
YEAR_MAX = 2100

FIELD_NAME = "name"
FIELD_START = "start_date"
FIELD_END = "end_date"
FIELD_DATE = "date"
FIELD_YEAR = "year"


@dataclass(frozen=True, slots=True, order=True)
class SourceHoliday:
    """Date chargée depuis une source ; ``estimated`` : fête lunaire « à confirmer » ;
    ``kind`` : jour férié ou jour travaillé exceptionnel (nom vide possible)."""

    date: date
    name: str
    estimated: bool = False
    kind: str = KIND_HOLIDAY


@dataclass(frozen=True, slots=True)
class HolidayLoad:
    """Chargement d'une année pour (pays, zone) : source, date de consultation, et la source
    officielle injoignable (``failed_source``) quand les dates sont celles du repli."""

    country_code: str
    holiday_zone: str | None
    year: int
    source: str
    consulted_at: datetime
    failed_source: str | None
    holidays: tuple[SourceHoliday, ...]


@dataclass(frozen=True, slots=True)
class HolidayOverride:
    """Correction indexée par date. ``manual`` : ajout à la main à ``date`` (action
    ``add``) ; sinon correction de la date de la source ``date`` (``delete``, ``correct``
    avec ``new_date`` et ``name``, ``confirm``). ``kind`` : sorte d'un ajout à la main ; une
    correction de la source hérite de la sorte de sa date (``kind`` n'y est qu'informatif)."""

    date: date
    manual: bool
    action: str
    name: str | None = None
    new_date: date | None = None
    kind: str = KIND_HOLIDAY


@dataclass(frozen=True, slots=True)
class EffectiveHoliday:
    """Jour férié de la liste effective. ``key`` : date d'origine (celle de la source, ou
    de l'ajout à la main), qui désigne la date dans les corrections."""

    date: date
    name: str
    origin: str
    key: date
    corrected: bool = False
    to_confirm: bool = False
    kind: str = KIND_HOLIDAY


@dataclass(frozen=True, slots=True)
class DeletedHoliday:
    """Date de la source supprimée, affichée grisée avec « Rétablir » ; ``key`` = ``date``."""

    key: date
    name: str
    date: date
    kind: str = KIND_HOLIDAY


@dataclass(frozen=True, slots=True)
class SourceResult:
    """Dates renvoyées par un chargement, et la source qui les a fournies."""

    source: str
    failed_source: str | None
    holidays: tuple[SourceHoliday, ...]


def _refuse(code: Code, field: str, **params: Any) -> EstablishmentRuleError:
    return EstablishmentRuleError(code, {"field": field, **params})


def validate_year(year: object) -> int:
    if isinstance(year, bool) or not isinstance(year, int) or not YEAR_MIN <= year <= YEAR_MAX:
        raise _refuse(Code.ANNEE_INVALIDE, FIELD_YEAR, min_year=YEAR_MIN, max_year=YEAR_MAX)
    return year


def validate_kind(kind: object) -> str:
    """Sorte d'une entrée : ``holiday`` ou ``workday`` (l'API ne laisse passer que celles-ci)."""
    if kind not in KINDS:
        raise ValueError(f"sorte inconnue : {kind!r}")
    return str(kind)


def clean_holiday_name(value: object, kind: str = KIND_HOLIDAY) -> str:
    """Nom libre sans espaces autour ni répétés, au plus 80 caractères ; obligatoire pour un
    jour férié, facultatif (``""``) pour un jour travaillé."""
    cleaned = " ".join(value.split()) if isinstance(value, str) else ""
    if not cleaned and kind == KIND_WORKDAY:
        return ""
    if not cleaned or len(cleaned) > HOLIDAY_NAME_MAX_LENGTH:
        raise _refuse(Code.NOM_FERIE_INVALIDE, FIELD_NAME, max_length=HOLIDAY_NAME_MAX_LENGTH)
    return cleaned


def period_dates(start: date, end: date | None) -> list[date]:
    """Jours d'« Un jour » (``end`` nul) ou d'« Une période » (du … au …, bornes comprises)."""
    validate_year(start.year)
    if end is None:
        return [start]
    if end < start or (end - start).days >= PERIOD_MAX_DAYS or end.year > YEAR_MAX:
        raise _refuse(Code.PERIODE_FERIE_INVALIDE, FIELD_END, max_days=PERIOD_MAX_DAYS)
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def validate_move(key: date, new_date: date) -> date:
    """Le jour corrigé reste dans l'année de la date d'origine."""
    if new_date.year != key.year:
        raise _refuse(Code.DATE_FERIE_INVALIDE, FIELD_DATE, year=key.year)
    return new_date


_PRIORITY = {ORIGIN_SOURCE: 0, "corrected": 1, ORIGIN_MANUAL: 2}


def _priority(entry: EffectiveHoliday) -> int:
    if entry.origin == ORIGIN_MANUAL:
        return _PRIORITY[ORIGIN_MANUAL]
    return _PRIORITY["corrected"] if entry.corrected else _PRIORITY[ORIGIN_SOURCE]


def effective(
    year: int, load: HolidayLoad | None, overrides: Iterable[HolidayOverride]
) -> list[EffectiveHoliday]:
    """Liste effective de ``year`` : le chargement (s'il existe) avec les corrections
    appliquées, triée par date. Une seule entrée par date (ajout à la main > date corrigée
    > date de la source)."""
    source: dict[date, EffectiveHoliday] = {}
    if load is not None:
        for holiday in load.holidays:
            if holiday.date.year == year:
                source[holiday.date] = EffectiveHoliday(
                    date=holiday.date,
                    name=holiday.name,
                    origin=ORIGIN_SOURCE,
                    key=holiday.date,
                    to_confirm=holiday.estimated and holiday.kind == KIND_HOLIDAY,
                    kind=holiday.kind,
                )
    entries: list[EffectiveHoliday] = []
    for override in overrides:
        if override.date.year != year:
            continue
        if override.manual:
            if override.action == ACTION_ADD and (
                override.name or override.kind == KIND_WORKDAY
            ):
                entries.append(
                    EffectiveHoliday(
                        date=override.date,
                        name=override.name or "",
                        origin=ORIGIN_MANUAL,
                        key=override.date,
                        kind=override.kind,
                    )
                )
            continue
        original = source.get(override.date)
        if original is None:
            continue
        if override.action == ACTION_DELETE:
            del source[override.date]
        elif override.action == ACTION_CONFIRM:
            source[override.date] = replace(original, to_confirm=False)
        elif override.action == ACTION_CORRECT:
            del source[override.date]
            entries.append(
                replace(
                    original,
                    date=override.new_date or override.date,
                    name=original.name if override.name is None else override.name,
                    corrected=True,
                    to_confirm=False,
                )
            )
    entries.extend(source.values())
    best: dict[date, EffectiveHoliday] = {}
    for entry in entries:
        current = best.get(entry.date)
        if current is None or _priority(entry) > _priority(current):
            best[entry.date] = entry
    return sorted(best.values(), key=lambda entry: entry.date)


def deleted(
    year: int, load: HolidayLoad | None, overrides: Iterable[HolidayOverride]
) -> list[DeletedHoliday]:
    """Dates de la source de ``year`` supprimées par une correction ``delete``, triées par
    date ; :func:`effective` ne les compte pas."""
    if load is None:
        return []
    removed = {
        o.date
        for o in overrides
        if not o.manual and o.action == ACTION_DELETE and o.date.year == year
    }
    return sorted(
        (
            DeletedHoliday(key=h.date, name=h.name, date=h.date, kind=h.kind)
            for h in load.holidays
            if h.date.year == year and h.date in removed
        ),
        key=lambda d: d.date,
    )


def to_confirm_block(
    holidays: Iterable[EffectiveHoliday], key: date
) -> list[EffectiveHoliday] | None:
    """Bloc de dates de la source « à confirmer » consécutives (jours qui se suivent) qui
    contient la date d'origine ``key``, trié par date ; ``None`` si ``key`` n'est pas une
    date de la source de la liste effective. Une date qui n'est pas « à confirmer » forme
    seule son bloc."""
    entries = list(holidays)
    found = next((h for h in entries if h.origin == ORIGIN_SOURCE and h.key == key), None)
    if found is None:
        return None
    if not found.to_confirm:
        return [found]
    pending = {h.date: h for h in entries if h.origin == ORIGIN_SOURCE and h.to_confirm}
    block = [found]
    day = found.date - timedelta(days=1)
    while day in pending:
        block.insert(0, pending[day])
        day -= timedelta(days=1)
    day = found.date + timedelta(days=1)
    while day in pending:
        block.append(pending[day])
        day += timedelta(days=1)
    return block


def reminders(today: date, holidays: Iterable[EffectiveHoliday]) -> list[EffectiveHoliday]:
    """Dates « à confirmer » qui tombent dans les 14 prochains jours (aujourd'hui compris)."""
    last = today + timedelta(days=REMINDER_DAYS)
    return sorted(
        (h for h in holidays if h.to_confirm and today <= h.date <= last),
        key=lambda h: h.date,
    )
