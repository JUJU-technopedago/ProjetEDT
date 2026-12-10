"""Cas d'usage des jours fériés de l'établissement actif (story 2.6).

L'appartenance du compte à l'établissement est vérifiée avant (``require_establishment``).
Une année est chargée à sa première ouverture, une seule fois par (établissement, pays,
zone, année) ; seuls ce chargement et « Recharger depuis la source » appellent une source
(réseau pour une source officielle). Les corrections sont stockées à part et priment
toujours ; elles sont rangées sous le pays et la zone actuels de l'établissement. La liste
effective vient de :func:`edt.domain.holidays.effective`.

Story 2.10 : les jours travaillés exceptionnels sont chargés, ajoutés et corrigés comme les
jours fériés ; un jour porte au plus une entrée, toutes sortes confondues.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta

from edt.domain.establishment import EstablishmentRuleError
from edt.domain.holidays import (
    ACTION_ADD,
    ACTION_CONFIRM,
    ACTION_CORRECT,
    ACTION_DELETE,
    KIND_HOLIDAY,
    ORIGIN_MANUAL,
    REMINDER_DAYS,
    DeletedHoliday,
    EffectiveHoliday,
    HolidayLoad,
    HolidayOverride,
    SourceHoliday,
    SourceResult,
    clean_holiday_name,
    deleted,
    effective,
    period_dates,
    reminders,
    to_confirm_block,
    validate_kind,
    validate_move,
    validate_year,
)
from edt.domain.ports import (
    Clock,
    Establishment,
    HolidayRepository,
    HolidaySource,
    HolidaySourceUnavailableError,
    HolidayYearNotCoveredError,
)

__all__ = [
    "CountryNotSetError",
    "DateTakenError",
    "EstablishmentRuleError",
    "HolidayNotFoundError",
    "HolidayService",
    "HolidayYear",
]

logger = logging.getLogger("edt.holidays")


class CountryNotSetError(Exception):
    """L'établissement n'a pas encore de pays : aucune liste à charger."""


class HolidayNotFoundError(Exception):
    """Aucun jour férié à cette date (ou d'un autre établissement : même refus)."""


class DateTakenError(Exception):
    """Un autre jour férié tombe déjà au jour demandé."""

    def __init__(self, day: date) -> None:
        super().__init__(day.isoformat())
        self.day = day


@dataclass(frozen=True, slots=True)
class HolidayYear:
    """Liste effective d'une année, son chargement, ses dates de la source supprimées, et
    les dates à confirmer des 14 prochains jours (toutes années chargées confondues)."""

    year: int
    load: HolidayLoad
    holidays: list[EffectiveHoliday]
    deleted: list[DeletedHoliday]
    reminders: list[EffectiveHoliday]


def _country(establishment: Establishment) -> str:
    if establishment.country_code is None:
        raise CountryNotSetError(establishment.id)
    return establishment.country_code


class HolidayService:
    def __init__(
        self,
        holidays: HolidayRepository,
        official: Mapping[str, HolidaySource],
        fallback: HolidaySource,
        clock: Clock,
    ) -> None:
        self._holidays = holidays
        self._official = official
        self._fallback = fallback
        self._clock = clock

    # --- Chargement -------------------------------------------------------

    def _fetch(self, country_code: str, holiday_zone: str | None, year: int) -> SourceResult:
        """Source officielle du pays ; hors de son horizon, ou injoignable, python-holidays."""
        failed: str | None = None
        official = self._official.get(country_code)
        if official is not None:
            try:
                dates = official.fetch(country_code, holiday_zone, year)
                return SourceResult(official.name, None, tuple(dates))
            except HolidayYearNotCoveredError:
                pass
            except HolidaySourceUnavailableError as exc:
                logger.warning(
                    "source officielle indisponible",
                    extra={"source": official.name, "year": year, "reason": str(exc)},
                )
                failed = official.name
        dates = self._fallback.fetch(country_code, holiday_zone, year)
        return SourceResult(self._fallback.name, failed, tuple(dates))

    def _load(self, establishment: Establishment, year: int, *, reload: bool) -> HolidayLoad:
        country = _country(establishment)
        zone = establishment.holiday_zone
        if not reload:
            existing = self._holidays.get_load(establishment.id, country, zone, year)
            if existing is not None:
                return existing
        result = self._fetch(country, zone, year)
        load = HolidayLoad(
            country_code=country,
            holiday_zone=zone,
            year=year,
            source=result.source,
            consulted_at=self._clock.now(),
            failed_source=result.failed_source,
            holidays=result.holidays,
        )
        return self._holidays.save_load(establishment.id, load, replace=reload)

    def _overrides(self, establishment: Establishment, year: int) -> list[HolidayOverride]:
        """Corrections de ``year`` pour le pays et la zone actuels de l'établissement."""
        return self._holidays.list_overrides(
            establishment.id, _country(establishment), establishment.holiday_zone, year
        )

    def _write(
        self,
        establishment: Establishment,
        remove: list[tuple[date, bool]],
        upsert: list[HolidayOverride],
    ) -> None:
        self._holidays.apply_overrides(
            establishment.id,
            _country(establishment),
            establishment.holiday_zone,
            remove=remove,
            upsert=upsert,
        )

    def _effective(
        self, establishment: Establishment, year: int, load: HolidayLoad | None
    ) -> list[EffectiveHoliday]:
        return effective(year, load, self._overrides(establishment, year))

    def _reminders(self, establishment: Establishment) -> list[EffectiveHoliday]:
        """Dates à confirmer des 14 prochains jours, dans les années déjà chargées (aucun
        chargement ici)."""
        today = self._clock.now().date()
        country = _country(establishment)
        found: list[EffectiveHoliday] = []
        for year in sorted({today.year, (today + timedelta(days=REMINDER_DAYS)).year}):
            load = self._holidays.get_load(
                establishment.id, country, establishment.holiday_zone, year
            )
            if load is not None:
                found.extend(reminders(today, self._effective(establishment, year, load)))
        return found

    def _year(
        self, establishment: Establishment, year: int, *, reload: bool = False
    ) -> HolidayYear:
        load = self._load(establishment, year, reload=reload)
        overrides = self._overrides(establishment, year)
        return HolidayYear(
            year=year,
            load=load,
            holidays=effective(year, load, overrides),
            deleted=deleted(year, load, overrides),
            reminders=self._reminders(establishment),
        )

    def get_year(self, establishment: Establishment, year: object) -> HolidayYear:
        """Liste effective de ``year`` ; l'année est chargée à sa première ouverture."""
        return self._year(establishment, validate_year(year))

    def reload(self, establishment: Establishment, year: object) -> HolidayYear:
        """Remplace le chargement (nouvelle consultation, source officielle retentée) ; les
        corrections sont gardées."""
        return self._year(establishment, validate_year(year), reload=True)

    # --- Corrections ------------------------------------------------------

    def _current(self, establishment: Establishment, year: int) -> list[EffectiveHoliday]:
        """Liste effective de ``year`` (chargée si besoin) ; une année hors bornes est
        refusée avant tout appel à la source."""
        load = self._load(establishment, validate_year(year), reload=False)
        return self._effective(establishment, year, load)

    def _find(
        self, establishment: Establishment, key: date, *, manual: bool
    ) -> tuple[EffectiveHoliday | None, list[EffectiveHoliday]]:
        """Jour férié désigné par ``key`` (``manual`` : ajout à la main, sinon date
        d'origine de la source) dans la liste effective, et cette liste."""
        holidays = self._current(establishment, key.year)
        found = next(
            (
                h
                for h in holidays
                if h.key == key and (h.origin == ORIGIN_MANUAL) == manual
            ),
            None,
        )
        return found, holidays

    def _source_original(self, establishment: Establishment, key: date) -> SourceHoliday | None:
        """Date d'origine ``key`` du chargement (même masquée), ou ``None``."""
        load = self._load(establishment, validate_year(key.year), reload=False)
        return next((h for h in load.holidays if h.date == key), None)

    @staticmethod
    def _check_free(
        holidays: list[EffectiveHoliday], moving: list[EffectiveHoliday], new_date: date
    ) -> None:
        """Aucune autre entrée (jour férié ou jour travaillé) que celles qu'on déplace
        (``moving``) à ``new_date``."""
        if any(h.date == new_date and all(h is not m for m in moving) for h in holidays):
            raise DateTakenError(new_date)

    def _check_same_kind(self, establishment: Establishment, days: list[date], kind: str) -> None:
        """Un jour porte au plus une entrée : un ajout à la main ne peut tomber sur une entrée
        de l'autre sorte (jour travaillé sur un jour férié, ou l'inverse). Sur une entrée de
        la même sorte, l'ajout à la main prime, comme en story 2.6 (« Fermeture de Noël » du
        24 au 31/12 couvre le 25/12). Lit le chargement déjà stocké, sans jamais en déclencher
        un (année non chargée : aucune date de la source)."""
        wanted = set(days)
        country = _country(establishment)
        for year in sorted({day.year for day in days}):
            load = self._holidays.get_load(
                establishment.id, country, establishment.holiday_zone, year
            )
            for holiday in self._effective(establishment, year, load):
                if holiday.date in wanted and holiday.kind != kind:
                    raise DateTakenError(holiday.date)

    def add(
        self,
        establishment: Establishment,
        start: date,
        end: date | None,
        name: object,
        kind: str = KIND_HOLIDAY,
    ) -> HolidayYear:
        """« Un jour » (``end`` nul) ou « Une période » (du … au …), jour férié (nom libre
        obligatoire) ou jour travaillé (nom facultatif) ; chaque jour est un ajout à la main,
        qui prime sur une date de la source."""
        _country(establishment)
        kind = validate_kind(kind)
        cleaned = clean_holiday_name(name, kind)
        days = period_dates(start, end)
        self._check_same_kind(establishment, days, kind)
        self._write(
            establishment,
            remove=[],
            upsert=[
                HolidayOverride(day, True, ACTION_ADD, cleaned, kind=kind) for day in days
            ],
        )
        return self._year(establishment, start.year)

    def update_manual(
        self, establishment: Establishment, key: date, name: object, new_date: date
    ) -> HolidayYear:
        """Renomme ou déplace un ajout à la main ; sa sorte est gardée."""
        found, holidays = self._find(establishment, key, manual=True)
        if found is None:
            raise HolidayNotFoundError(key)
        cleaned = clean_holiday_name(name, found.kind)
        validate_move(key, new_date)
        self._check_free(holidays, [found], new_date)
        self._write(
            establishment,
            remove=[(key, True)],
            upsert=[HolidayOverride(new_date, True, ACTION_ADD, cleaned, kind=found.kind)],
        )
        return self._year(establishment, key.year)

    def delete_manual(self, establishment: Establishment, key: date) -> HolidayYear:
        found, _ = self._find(establishment, key, manual=True)
        if found is None:
            raise HolidayNotFoundError(key)
        self._write(establishment, remove=[(key, True)], upsert=[])
        return self._year(establishment, key.year)

    def correct_source(
        self, establishment: Establishment, key: date, name: object, new_date: date
    ) -> HolidayYear:
        """Corrige le nom et/ou le jour d'une date de la source ; une date corrigée est
        confirmée. Un nom renvoyé identique au nom actuel est repris tel quel, sans la limite
        de longueur d'une saisie (un nom de la source peut la dépasser)."""
        found, holidays = self._find(establishment, key, manual=False)
        if found is None:
            raise HolidayNotFoundError(key)
        if isinstance(name, str) and found.name in (name, " ".join(name.split())):
            cleaned = found.name
        else:
            cleaned = clean_holiday_name(name, found.kind)
        validate_move(key, new_date)
        self._check_free(holidays, [found], new_date)
        unchanged = found.name == cleaned and found.date == new_date and not found.to_confirm
        if not unchanged:
            self._write(
                establishment,
                remove=[],
                upsert=[
                    HolidayOverride(
                        key, False, ACTION_CORRECT, cleaned, new_date, kind=found.kind
                    )
                ],
            )
        return self._year(establishment, key.year)

    def shift_source(self, establishment: Establishment, key: date, days: int) -> HolidayYear:
        """« Décaler d'un jour » (``days`` = -1 ou 1) : tout le bloc de dates « à confirmer »
        consécutives qui contient ``key`` est déplacé et confirmé ensemble (Aïd el-Fitr du 9
        au 11/3 → du 10 au 12/3), en une seule écriture ; noms inchangés. Sans effet sur une
        date qui n'est pas « à confirmer »."""
        holidays = self._current(establishment, key.year)
        block = to_confirm_block(holidays, key)
        if block is None:
            raise HolidayNotFoundError(key)
        if not block[0].to_confirm:
            # Déjà confirmée (requête envoyée deux fois, par exemple) : rien à décaler.
            return self._year(establishment, key.year)
        step = timedelta(days=days)
        moves = [(member, validate_move(member.key, member.date + step)) for member in block]
        for _, new_date in moves:
            self._check_free(holidays, block, new_date)
        self._write(
            establishment,
            remove=[],
            upsert=[
                HolidayOverride(member.key, False, ACTION_CORRECT, member.name, new_date)
                for member, new_date in moves
            ],
        )
        return self._year(establishment, key.year)

    def revert_source(self, establishment: Establishment, key: date) -> HolidayYear:
        """« Rétablir » une date de la source supprimée, ou « Revenir à la source » une date
        corrigée : la correction est retirée, la date réapparaît telle qu'elle a été chargée."""
        validate_year(key.year)
        _country(establishment)
        has_correction = any(
            o.date == key and not o.manual for o in self._overrides(establishment, key.year)
        )
        original = self._source_original(establishment, key) if has_correction else None
        if original is None:
            raise HolidayNotFoundError(key)
        # Un ajout à la main de l'autre sorte occupe le jour : la date rétablie y serait masquée.
        self._check_same_kind(establishment, [key], original.kind)
        self._write(establishment, remove=[(key, False)], upsert=[])
        return self._year(establishment, key.year)

    def delete_source(self, establishment: Establishment, key: date) -> HolidayYear:
        """Supprime une date de la source : « Recharger » ne la rend pas."""
        original = self._source_original(establishment, key)
        if original is None:
            raise HolidayNotFoundError(key)
        self._write(
            establishment,
            remove=[],
            upsert=[HolidayOverride(key, False, ACTION_DELETE, kind=original.kind)],
        )
        return self._year(establishment, key.year)

    def confirm_source(self, establishment: Establishment, key: date) -> HolidayYear:
        """Valide telle quelle une date « à confirmer » ; sans effet sur une autre date."""
        found, _ = self._find(establishment, key, manual=False)
        if found is None:
            raise HolidayNotFoundError(key)
        if found.to_confirm:
            self._write(
                establishment,
                remove=[],
                upsert=[HolidayOverride(key, False, ACTION_CONFIRM)],
            )
        return self._year(establishment, key.year)
