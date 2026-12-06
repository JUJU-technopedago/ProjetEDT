"""Cas d'usage des établissements : création, rattachement des comptes, appartenance,
réglages, logo et état des onglets de la page Établissement."""

from __future__ import annotations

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
from edt.domain.ports import (
    AccountRepository,
    Clock,
    CourseTypeRepository,
    Establishment,
    EstablishmentMembers,
    EstablishmentRepository,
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
    ) -> None:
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
        )

    def update_settings(
        self,
        establishment_id: int,
        name: str,
        country_code: str | None,
        holiday_zone: str | None,
        overtime_threshold_pct: Any,
    ) -> Establishment:
        """Remplace nom, pays, zone et seuil ; rien n'est écrit si une règle est refusée."""
        settings = validate_settings(name, country_code, holiday_zone, overtime_threshold_pct)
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

    def tabs(self, establishment: Establishment) -> list[TabStatus]:
        """État et résumé des cinq onglets de la page Établissement."""
        return tab_statuses(
            self.settings_of(establishment),
            room_count=self._rooms.count(establishment.id),
            course_type_count=self._course_types.count(establishment.id),
            teacher_count=self._teachers.count_active(establishment.id),
        )
