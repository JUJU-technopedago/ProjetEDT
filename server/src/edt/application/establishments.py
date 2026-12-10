"""Cas d'usage des établissements : création, rattachement des comptes, appartenance,
réglages, logo et état des onglets de la page Établissement."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from edt.domain.codes import Code
from edt.domain.establishment import (
    LOGO_MAX_BYTES,
    LOGO_SVG_HEIGHT,
    NAME_MAX_LENGTH,
    EstablishmentRuleError,
    EstablishmentSettings,
    TabStatus,
    clean_name,
    tab_statuses,
    validate_settings,
)
from edt.domain.absence import absences_aligned
from edt.domain.holidays import KIND_WORKDAY, effective
from edt.domain.unavailability import aligned
from edt.domain.ports import (
    AbsenceRepository,
    AccountRepository,
    Clock,
    CourseTypeRepository,
    Establishment,
    EstablishmentMembers,
    EstablishmentRepository,
    HolidayRepository,
    ImageRejectedError,
    LogoConverter,
    RoomRepository,
    TeacherRepository,
)
from edt.domain.text import fold

__all__ = [
    "LOGO_MEDIA_TYPES",
    "EstablishmentNameError",
    "EstablishmentNotFoundError",
    "EstablishmentRuleError",
    "EstablishmentService",
    "TimeStepConflictError",
    "UnknownAccountError",
]

PNG = "image/png"
SVG = "image/svg+xml"
LOGO_MEDIA_TYPES = (PNG, SVG)


class EstablishmentNameError(Exception):
    """Nom d'établissement vide ou trop long."""


class EstablishmentNotFoundError(Exception):
    """Établissement inexistant, ou auquel le compte n'est pas rattaché (même refus)."""


class UnknownAccountError(Exception):
    """Aucun compte ne porte cet identifiant."""


class TimeStepConflictError(Exception):
    """Pas de saisie refusé (``PAS_HORAIRE_INCOMPATIBLE``) : ``count`` professeurs (archivés
    compris) ont une plage ou une absence qui n'est pas sur ce pas. Jamais d'arrondi silencieux."""

    def __init__(self, count: int) -> None:
        super().__init__(count)
        self.count = count


class EstablishmentService:
    def __init__(
        self,
        accounts: AccountRepository,
        establishments: EstablishmentRepository,
        clock: Clock,
        logos: LogoConverter,
        rooms: RoomRepository,
        course_types: CourseTypeRepository,
        teachers: TeacherRepository,
        holidays: HolidayRepository,
        absences: AbsenceRepository,
        countries: frozenset[str],
        regions: Mapping[str, Sequence[tuple[str, str]]] | None = None,
    ) -> None:
        self._holidays = holidays
        self._absences = absences
        self._countries = countries
        # Régions par pays : ``(code, nom)`` ; France et pays sans région absents.
        self._regions = {code: list(items) for code, items in (regions or {}).items()}
        self._region_codes = {
            code: frozenset(region for region, _ in items) for code, items in self._regions.items()
        }
        self._rooms = rooms
        self._course_types = course_types
        self._teachers = teachers
        self._accounts = accounts
        self._establishments = establishments
        self._clock = clock
        self._logos = logos

    # --- Exploitation (CLI) -----------------------------------------------

    def create(self, name: str) -> Establishment:
        try:
            cleaned = clean_name(name)
        except EstablishmentRuleError:
            if not name.strip():
                raise EstablishmentNameError(
                    "Le nom de l'établissement ne peut pas être vide."
                ) from None
            raise EstablishmentNameError(
                f"Le nom de l'établissement ne peut pas dépasser {NAME_MAX_LENGTH} caractères."
            ) from None
        return self._establishments.add(cleaned, self._clock.now())

    def list_with_members(self) -> list[EstablishmentMembers]:
        return self._establishments.list_with_members()

    def _resolve(self, username: str, establishment_id: int) -> tuple[int, Establishment]:
        account = self._accounts.get_by_username(username)
        if account is None:
            raise UnknownAccountError(username)
        establishment = self._establishments.get(establishment_id)
        if establishment is None:
            raise EstablishmentNotFoundError(establishment_id)
        return account.id, establishment

    def grant(self, username: str, establishment_id: int) -> tuple[Establishment, bool]:
        """Rattache le compte ; renvoie l'établissement et ``False`` s'il l'était déjà."""
        account_id, establishment = self._resolve(username, establishment_id)
        return establishment, self._establishments.grant(account_id, establishment.id)

    def revoke(self, username: str, establishment_id: int) -> tuple[Establishment, bool]:
        """Retire le rattachement ; renvoie l'établissement et ``False`` s'il n'existait pas."""
        account_id, establishment = self._resolve(username, establishment_id)
        return establishment, self._establishments.revoke(account_id, establishment.id)

    # --- Compte connecté (API) --------------------------------------------

    def list_for_account(self, account_id: int) -> list[Establishment]:
        """Établissements du compte, triés par nom (casse et accents ignorés) puis identifiant."""
        return sorted(
            self._establishments.list_for_account(account_id),
            key=lambda e: (fold(e.name), e.id),
        )

    def get_for_account(self, account_id: int, establishment_id: int) -> Establishment:
        establishment = self._establishments.get_for_account(account_id, establishment_id)
        if establishment is None:
            raise EstablishmentNotFoundError(establishment_id)
        return establishment

    # --- Réglages de l'établissement actif (story 2.1) ---------------------
    # L'appartenance est vérifiée avant (``require_establishment``) : ces méthodes ne
    # reçoivent qu'un établissement accessible au compte.

    @staticmethod
    def settings_of(establishment: Establishment) -> EstablishmentSettings:
        return EstablishmentSettings(
            name=establishment.name,
            country_code=establishment.country_code,
            holiday_zone=establishment.holiday_zone,
            overtime_threshold_pct=establishment.overtime_threshold_pct,
            time_step_minutes=establishment.time_step_minutes,
            date_input_format=establishment.date_input_format,
        )

    def update_settings(
        self,
        establishment_id: int,
        name: str,
        country_code: str | None,
        holiday_zone: str | None,
        overtime_threshold_pct: Any,
        time_step_minutes: Any,
        date_input_format: Any,
    ) -> Establishment:
        """Remplace nom, pays, zone, seuil, pas de saisie et format des dates ; rien n'est écrit si une règle
        est refusée. Lève :class:`EstablishmentRuleError` ou :class:`TimeStepConflictError`
        (des professeurs, archivés compris, ont une plage ou une absence hors du nouveau pas)."""
        settings = validate_settings(
            name,
            country_code,
            holiday_zone,
            overtime_threshold_pct,
            self._countries,
            self._region_codes,
            time_step_minutes=time_step_minutes,
            date_input_format=date_input_format,
        )
        current = self._establishments.get(establishment_id)
        if current is None:
            raise EstablishmentNotFoundError(establishment_id)
        # Seul le passage à 1 h peut rendre des plages existantes invalides (à 30 min, la
        # base n'admet que des multiples de 30) : vérifié seulement quand le pas y passe.
        if settings.time_step_minutes == 60 and current.time_step_minutes != 60:
            step = settings.time_step_minutes
            # Un professeur compte une fois, qu'il ait une plage, une absence ou les deux.
            misaligned = {
                teacher.id
                for teacher in self._teachers.list(establishment_id)
                if not aligned(teacher.weekly_unavailability, step)
            } | {
                item.teacher_id
                for item in self._absences.list_for_establishment(establishment_id)
                if not absences_aligned((item.absence,), step)
            }
            if misaligned:
                raise TimeStepConflictError(len(misaligned))
        updated = self._establishments.update_settings(
            establishment_id, settings, self._clock.now()
        )
        if updated is None:
            raise EstablishmentNotFoundError(establishment_id)
        return updated

    def set_logo(self, establishment_id: int, data: bytes, media_type: str) -> None:
        """Enregistre le logo (PNG tel quel, SVG converti) ; le précédent reste en cas de refus."""
        if len(data) > LOGO_MAX_BYTES:
            raise EstablishmentRuleError(Code.LOGO_TROP_LOURD)
        try:
            if media_type == PNG:
                png = self._logos.png_from_png(data)
            elif media_type == SVG:
                png = self._logos.png_from_svg(data, LOGO_SVG_HEIGHT)
            else:
                raise EstablishmentRuleError(Code.LOGO_FORMAT_REFUSE)
        except ImageRejectedError:
            raise EstablishmentRuleError(Code.LOGO_FORMAT_REFUSE) from None
        if not self._establishments.set_logo(establishment_id, png, self._clock.now()):
            raise EstablishmentNotFoundError(establishment_id)

    def remove_logo(self, establishment_id: int) -> None:
        if not self._establishments.set_logo(establishment_id, None, self._clock.now()):
            raise EstablishmentNotFoundError(establishment_id)

    def get_logo(self, establishment_id: int) -> bytes | None:
        return self._establishments.get_logo(establishment_id)

    def countries(self) -> list[str]:
        """Codes des pays pris en charge, triés."""
        return sorted(self._countries)

    def regions(self, country_code: str) -> list[tuple[str, str]]:
        """Régions ``(code, nom)`` du pays ; vide pour la France et un pays sans région."""
        return list(self._regions.get(country_code, ()))

    def _holiday_summary(self, establishment: Establishment) -> tuple[int, int, int] | None:
        """``(année en cours, jours fériés effectifs, jours travaillés exceptionnels
        effectifs)`` si l'année en cours est chargée pour le pays et la zone ; ne charge rien
        (aucun appel réseau)."""
        if establishment.country_code is None:
            return None
        year = self._clock.now().year
        load = self._holidays.get_load(
            establishment.id, establishment.country_code, establishment.holiday_zone, year
        )
        if load is None:
            return None
        overrides = self._holidays.list_overrides(
            establishment.id, establishment.country_code, establishment.holiday_zone, year
        )
        entries = effective(year, load, overrides)
        workdays = sum(1 for entry in entries if entry.kind == KIND_WORKDAY)
        return year, len(entries) - workdays, workdays

    def tabs(self, establishment: Establishment) -> list[TabStatus]:
        """État et résumé des cinq onglets de la page Établissement."""
        return tab_statuses(
            self.settings_of(establishment),
            room_count=self._rooms.count(establishment.id),
            course_type_count=self._course_types.count(establishment.id),
            teacher_count=self._teachers.count_active(establishment.id),
            holidays=self._holiday_summary(establishment),
        )
