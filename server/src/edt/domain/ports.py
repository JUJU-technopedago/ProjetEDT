"""Ports du domaine : interfaces que les adaptateurs implémentent."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Protocol

from edt.domain.absence import Absence
from edt.domain.course_types import CourseTypeFields
from edt.domain.establishment import (
    DEFAULT_DATE_INPUT_FORMAT,
    DEFAULT_TIME_STEP_MINUTES,
    EstablishmentSettings,
)
from edt.domain.holidays import HolidayLoad, HolidayOverride, SourceHoliday
from edt.domain.months import Month, MonthHolidaySnapshot, MonthSnapshot
from edt.domain.teachers import TeacherFields, TeacherState
from edt.domain.unavailability import UnavailabilitySlot


@dataclass(frozen=True, slots=True)
class Account:
    """Compte de connexion ; le mot de passe n'est connu que par son hash."""

    id: int
    username: str
    password_hash: str


@dataclass(frozen=True, slots=True)
class AuthSession:
    """Session de connexion ; le jeton n'est connu que par son SHA-256."""

    token_hash: str
    account_id: int
    username: str
    expires_at: datetime
    last_activity_at: datetime


class AccountRepository(Protocol):
    def get_by_username(self, username: str) -> Account | None: ...

    def add(self, username: str, password_hash: str, created_at: datetime) -> Account: ...

    def update_password_hash(self, account_id: int, password_hash: str) -> None: ...


class SessionRepository(Protocol):
    def add(
        self,
        token_hash: str,
        account_id: int,
        expires_at: datetime,
        created_at: datetime,
    ) -> None: ...

    def get(self, token_hash: str) -> AuthSession | None: ...

    def touch(self, token_hash: str, expires_at: datetime, last_activity_at: datetime) -> None: ...

    def delete(self, token_hash: str) -> None: ...

    def delete_all_for_account(self, account_id: int) -> None: ...

    def delete_expired(self, now: datetime) -> None: ...


# --- Établissements (story 1.6) -------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Establishment:
    """Établissement (Alliance) dont les données sont isolées des autres.

    Réglages (story 2.1) : pays (``None`` tant que l'établissement n'est pas réglé), zone
    (France), seuil de dépassement ; ``logo_version`` est ``None`` sans logo et change à
    chaque envoi.
    """

    id: int
    name: str
    country_code: str | None = None
    holiday_zone: str | None = None
    overtime_threshold_pct: int = 0
    logo_version: str | None = None
    # Pas de saisie des horaires (story 2.9) : 30 ou 60 minutes.
    time_step_minutes: int = DEFAULT_TIME_STEP_MINUTES
    # Format de saisie des dates (story 2.11) : ``DD/MM/YYYY`` ou ``YYYY/MM/DD``.
    date_input_format: str = DEFAULT_DATE_INPUT_FORMAT


@dataclass(frozen=True, slots=True)
class EstablishmentMembers:
    """Établissement et identifiants des comptes qui y sont rattachés."""

    establishment: Establishment
    usernames: tuple[str, ...]


class EstablishmentRepository(Protocol):
    def add(self, name: str, created_at: datetime) -> Establishment: ...

    def get(self, establishment_id: int) -> Establishment | None: ...

    def list_with_members(self) -> list[EstablishmentMembers]: ...

    def list_for_account(self, account_id: int) -> list[Establishment]: ...

    def get_for_account(self, account_id: int, establishment_id: int) -> Establishment | None:
        """L'établissement s'il existe et si le compte y est rattaché, ``None`` sinon."""
        ...

    def grant(self, account_id: int, establishment_id: int) -> bool:
        """Rattache le compte ; ``False`` s'il l'était déjà."""
        ...

    def revoke(self, account_id: int, establishment_id: int) -> bool:
        """Retire le rattachement ; ``False`` s'il n'existait pas."""
        ...

    def update_settings(
        self,
        establishment_id: int,
        settings: EstablishmentSettings,
        updated_at: datetime,
    ) -> Establishment | None:
        """Remplace nom, pays, zone, seuil et pas de saisie ; ``None`` si l'établissement
        n'existe pas."""
        ...

    def set_logo(self, establishment_id: int, png: bytes | None, updated_at: datetime) -> bool:
        """Enregistre (ou retire avec ``None``) le logo ; ``False`` si l'établissement n'existe pas."""
        ...

    def get_logo(self, establishment_id: int) -> bytes | None: ...


# --- Salles (story 2.2) ------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Room:
    """Salle d'un établissement : nom seul."""

    id: int
    name: str


class NameTakenError(Exception):
    """Le nom (clé normalisée) est déjà pris dans l'établissement."""


class RestoreConflictError(Exception):
    """« Annuler » impossible : l'état actuel n'est plus celui attendu, ou l'état précédent
    ne peut plus être rétabli."""


class RoomNotFoundError(Exception):
    """Salle inconnue, ou d'un autre établissement (même refus)."""


class RoomRepository(Protocol):
    """Chaque méthode ne voit que les salles de ``establishment_id``."""

    def list(self, establishment_id: int) -> list[Room]: ...

    def count(self, establishment_id: int) -> int: ...

    def add(self, establishment_id: int, name: str, name_key: str, now: datetime) -> Room:
        """Lève :class:`NameTakenError`."""
        ...

    def rename(
        self, establishment_id: int, room_id: int, name: str, name_key: str, now: datetime
    ) -> Room:
        """Lève :class:`RoomNotFoundError` ou :class:`NameTakenError`."""
        ...

    def delete(self, establishment_id: int, room_id: int) -> Room:
        """Renvoie la salle supprimée ; lève :class:`RoomNotFoundError`."""
        ...

    def restore(
        self,
        establishment_id: int,
        room_id: int,
        expected: str | None,
        previous: tuple[str, str] | None,
        now: datetime,
    ) -> None:
        """Compare-and-set en une transaction : si la salle a le nom ``expected`` (ou
        n'existe pas, pour ``None``), rétablit ``previous`` (``(nom, clé)``) : renommée,
        supprimée (``None``) ou recréée avec le même id.

        Lève :class:`RoomNotFoundError` si l'id appartient à un autre établissement ou n'a
        jamais été attribué, :class:`RestoreConflictError` sinon en cas de refus.
        """
        ...


# --- Types de cours (story 2.3) ----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CourseType:
    """Type de cours d'un établissement : horaires fixes, durée de session, volume."""

    id: int
    name: str
    weekdays: tuple[int, ...]
    start_minute: int
    end_minute: int
    session_weeks: int
    planned_minutes: int

    def fields(self) -> CourseTypeFields:
        return CourseTypeFields(
            name=self.name,
            weekdays=self.weekdays,
            start_minute=self.start_minute,
            end_minute=self.end_minute,
            session_weeks=self.session_weeks,
            planned_minutes=self.planned_minutes,
        )


class CourseTypeNotFoundError(Exception):
    """Type de cours inconnu, ou d'un autre établissement (même refus)."""


class CourseTypeRepository(Protocol):
    """Chaque méthode ne voit que les types de cours de ``establishment_id``. Les noms
    passés sont déjà nettoyés, avec leur clé d'unicité ``name_key``."""

    def list(self, establishment_id: int) -> list[CourseType]: ...

    def count(self, establishment_id: int) -> int: ...

    def add(
        self, establishment_id: int, fields: CourseTypeFields, name_key: str, now: datetime
    ) -> CourseType:
        """Lève :class:`NameTakenError`."""
        ...

    def replace(
        self,
        establishment_id: int,
        course_type_id: int,
        fields: CourseTypeFields,
        name_key: str,
        now: datetime,
    ) -> CourseType:
        """Remplace tous les champs ; lève :class:`CourseTypeNotFoundError` ou
        :class:`NameTakenError`."""
        ...

    def delete(self, establishment_id: int, course_type_id: int) -> CourseType:
        """Renvoie le type supprimé ; lève :class:`CourseTypeNotFoundError`."""
        ...

    def restore(
        self,
        establishment_id: int,
        course_type_id: int,
        expected: CourseTypeFields | None,
        previous: tuple[CourseTypeFields, str] | None,
        now: datetime,
    ) -> None:
        """Compare-and-set en une transaction sur l'état complet : si le type vaut
        ``expected`` (ou n'existe pas, pour ``None``), rétablit ``previous`` (``(champs,
        clé)``) : remplacé, supprimé (``None``) ou recréé avec le même id.

        Lève :class:`CourseTypeNotFoundError` si l'id appartient à un autre établissement
        ou n'a jamais été attribué, :class:`RestoreConflictError` sinon en cas de refus.
        """
        ...


# --- Professeurs (story 2.4) -------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Teacher:
    """Professeur d'un établissement : nom, niveaux, volume habituel par mois. Archivé,
    jamais supprimé (AD-14)."""

    id: int
    first_name: str
    last_name: str
    allowed_levels: tuple[str, ...]
    preferred_levels: tuple[str, ...]
    planned_minutes: int
    archived: bool
    # Indisponibilités récurrentes (story 2.5), triées ; hors de l'état rétabli par « Annuler ».
    weekly_unavailability: tuple[UnavailabilitySlot, ...] = ()

    def fields(self) -> TeacherFields:
        return TeacherFields(
            first_name=self.first_name,
            last_name=self.last_name,
            allowed_levels=self.allowed_levels,
            preferred_levels=self.preferred_levels,
            planned_minutes=self.planned_minutes,
        )

    def state(self) -> TeacherState:
        return TeacherState(self.fields(), self.archived)


class TeacherNotFoundError(Exception):
    """Professeur inconnu, ou d'un autre établissement (même refus)."""


class TeacherActiveError(Exception):
    """Anonymisation refusée : le professeur n'est pas archivé."""


class TeacherRepository(Protocol):
    """Chaque méthode ne voit que les professeurs de ``establishment_id``. Aucune ne
    supprime un professeur, hors l'« Annuler » d'une création (:meth:`restore`)."""

    def list(self, establishment_id: int) -> list[Teacher]:
        """Tous les professeurs, archivés compris, avec leurs indisponibilités récurrentes."""
        ...

    def count_active(self, establishment_id: int) -> int: ...

    def add(self, establishment_id: int, fields: TeacherFields, now: datetime) -> Teacher: ...

    def replace(
        self, establishment_id: int, teacher_id: int, fields: TeacherFields, now: datetime
    ) -> Teacher:
        """Remplace les champs saisis (l'archivage ne change pas) ; lève
        :class:`TeacherNotFoundError`."""
        ...

    def set_archived(
        self, establishment_id: int, teacher_id: int, archived: bool, now: datetime
    ) -> Teacher:
        """Archive ou réactive ; lève :class:`TeacherNotFoundError`."""
        ...

    def anonymize(
        self,
        establishment_id: int,
        teacher_id: int,
        first_name: str,
        last_name: str,
        now: datetime,
    ) -> Teacher:
        """Remplace le nom d'un professeur archivé (niveaux et volume gardés) et supprime
        toutes ses absences datées dans la même transaction (RGPD, story 2.7) ; lève
        :class:`TeacherNotFoundError` ou :class:`TeacherActiveError`."""
        ...

    def replace_unavailability(
        self,
        establishment_id: int,
        teacher_id: int,
        slots: tuple[UnavailabilitySlot, ...],
        now: datetime,
    ) -> Teacher:
        """Remplace toutes les indisponibilités récurrentes (déjà fusionnées et triées) d'un
        professeur actif ; un changement compte comme une modification (``updated_at``).
        Lève :class:`TeacherNotFoundError`, y compris pour un professeur archivé."""
        ...

    def restore(
        self,
        establishment_id: int,
        teacher_id: int,
        expected: TeacherState,
        previous: TeacherState | None,
        now: datetime,
    ) -> None:
        """Compare-and-set en une transaction sur l'état complet : si le professeur vaut
        ``expected``, rétablit ``previous``. ``previous`` nul le supprime, seulement s'il
        n'a jamais été modifié depuis sa création (« Annuler » d'une création).

        Lève :class:`TeacherNotFoundError` si l'id n'est pas un professeur de
        l'établissement, :class:`RestoreConflictError` sinon en cas de refus.
        """
        ...


# --- Absences datées (story 2.7) ----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TeacherAbsence:
    """Absence enregistrée d'un professeur ; ``id`` n'est jamais réattribué."""

    id: int
    teacher_id: int
    absence: Absence


class AbsenceNotFoundError(Exception):
    """Absence inconnue, d'un autre professeur ou d'un autre établissement (même refus)."""


class AbsenceOverlapError(Exception):
    """Une autre absence du professeur (``existing``) recouvre celle à écrire."""

    def __init__(self, existing: TeacherAbsence) -> None:
        super().__init__(existing.id)
        self.existing = existing


class AbsenceRepository(Protocol):
    """Chaque méthode ne voit que les absences de ``establishment_id``. Le professeur
    (``teacher_id``) appartient à l'établissement : sinon :class:`TeacherNotFoundError`."""

    def list(self, establishment_id: int, teacher_id: int) -> list[TeacherAbsence]:
        """Absences du professeur, dans l'ordre chronologique."""
        ...

    def list_for_establishment(self, establishment_id: int) -> list[TeacherAbsence]:
        """Absences de tous les professeurs (archivés compris), en une requête."""
        ...

    def get(self, establishment_id: int, teacher_id: int, absence_id: int) -> TeacherAbsence:
        """Lève :class:`TeacherNotFoundError` ou :class:`AbsenceNotFoundError`."""
        ...

    def create(
        self, establishment_id: int, teacher_id: int, absence: Absence
    ) -> TeacherAbsence:
        """Contrôle de chevauchement sous le verrou d'écriture ; lève
        :class:`TeacherNotFoundError` ou :class:`AbsenceOverlapError`."""
        ...

    def update(
        self,
        establishment_id: int,
        teacher_id: int,
        absence_id: int,
        absence: Absence,
    ) -> TeacherAbsence:
        """Contrôle de chevauchement sous le verrou d'écriture (l'absence modifiée exclue) ;
        lève :class:`TeacherNotFoundError`, :class:`AbsenceNotFoundError` ou
        :class:`AbsenceOverlapError`."""
        ...

    def delete(self, establishment_id: int, teacher_id: int, absence_id: int) -> TeacherAbsence:
        """Renvoie l'absence supprimée ; lève :class:`TeacherNotFoundError` ou
        :class:`AbsenceNotFoundError`."""
        ...

    def restore(
        self,
        establishment_id: int,
        teacher_id: int,
        absence_id: int,
        absence: Absence,
    ) -> None:
        """« Annuler » une suppression, en une transaction : recrée ``absence`` avec le même
        id. Lève :class:`TeacherNotFoundError`, :class:`AbsenceNotFoundError` (id jamais
        attribué, ou d'un autre professeur), :class:`RestoreConflictError` si l'absence
        existe de nouveau ou si une autre absence du professeur occupe désormais sa place.
        """
        ...


# --- Jours fériés (story 2.6) -------------------------------------------------------------


class HolidaySourceUnavailableError(Exception):
    """La source est injoignable, ou sa réponse est illisible."""


class HolidayYearNotCoveredError(Exception):
    """La source ne publie pas cette année (hors de son horizon) : ce n'est pas un échec."""


class HolidaySource(Protocol):
    """Source de jours fériés nationaux ; ``name`` est affiché (« Source : … »)."""

    name: str

    def fetch(self, country_code: str, holiday_zone: str | None, year: int) -> list[SourceHoliday]:
        """Dates de ``year`` ; lève :class:`HolidaySourceUnavailableError` ou
        :class:`HolidayYearNotCoveredError`. Seul appel réseau des jours fériés."""
        ...


class HolidayRepository(Protocol):
    """Chaque méthode ne voit que les jours fériés de ``establishment_id``."""

    def get_load(
        self, establishment_id: int, country_code: str, holiday_zone: str | None, year: int
    ) -> HolidayLoad | None: ...

    def save_load(self, establishment_id: int, load: HolidayLoad, *, replace: bool) -> HolidayLoad:
        """Enregistre le chargement de (pays, zone, année). Sans ``replace``, un chargement
        déjà présent (ouverture concurrente) est gardé et renvoyé ; avec, il est remplacé.
        Les corrections ne sont jamais touchées."""
        ...

    def list_overrides(
        self, establishment_id: int, country_code: str, holiday_zone: str | None, year: int
    ) -> list[HolidayOverride]:
        """Corrections de (pays, zone) dont la date (d'origine ou d'ajout) tombe en ``year``."""
        ...

    def apply_overrides(
        self,
        establishment_id: int,
        country_code: str,
        holiday_zone: str | None,
        remove: list[tuple[date, bool]],
        upsert: list[HolidayOverride],
    ) -> None:
        """En une transaction, pour (pays, zone) : retire les corrections ``(date, manual)``
        de ``remove``, puis écrit celles d'``upsert`` (une seule par ``(date, manual)``, la
        nouvelle remplace l'ancienne)."""
        ...


# --- Mois de planification (story 3.1) ----------------------------------------------------


@dataclass(frozen=True, slots=True)
class MonthSession:
    """Session enregistrée d'un mois : horaires figés à la création. ``course_type_id`` est
    nul si le type de cours a été supprimé depuis."""

    id: int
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
class MonthSummary:
    """Ligne de la liste des mois."""

    month: Month
    session_count: int


@dataclass(frozen=True, slots=True)
class PlanningMonth:
    """Mois de planification, lu dans ses seules tables (AD-18)."""

    id: int
    month: Month
    overtime_threshold_pct: int
    manual_holidays: bool
    sessions: tuple[MonthSession, ...]
    teacher_count: int
    holidays: tuple[MonthHolidaySnapshot, ...]


class MonthExistsError(Exception):
    """Ce mois existe déjà dans l'établissement."""


class MonthRepository(Protocol):
    """Chaque méthode ne voit que les mois de ``establishment_id``."""

    def list(self, establishment_id: int) -> list[MonthSummary]:
        """Mois du plus récent au plus ancien."""
        ...

    def exists(self, establishment_id: int, month: Month) -> bool: ...

    def get(self, establishment_id: int, month: Month) -> PlanningMonth | None: ...

    def create(
        self, establishment_id: int, snapshot: MonthSnapshot, now: datetime
    ) -> PlanningMonth:
        """Écrit le mois et toute sa copie en une transaction, sous le verrou d'écriture ;
        revérifie l'unicité du mois (lève :class:`MonthExistsError`, rien n'est écrit)."""
        ...


class ImageRejectedError(Exception):
    """Fichier illisible, ou d'un format autre que celui annoncé."""


class LogoConverter(Protocol):
    def png_from_png(self, data: bytes) -> bytes:
        """Le PNG tel quel s'il est valide ; lève :class:`ImageRejectedError`."""
        ...

    def png_from_svg(self, data: bytes, height: int) -> bytes:
        """PNG de ``height`` px de haut, sans ressource externe ; lève :class:`ImageRejectedError`."""
        ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password_hash: str, password: str) -> bool: ...

    def needs_rehash(self, password_hash: str) -> bool: ...


class Clock(Protocol):
    def now(self) -> datetime:
        """Instant présent, en UTC avec fuseau."""
        ...


# --- Sauvegarde distante (story 1.5) ---------------------------------------------------


class StorageError(Exception):
    """Le stockage distant est injoignable, refuse l'opération ou ne connaît pas l'objet."""


class DatabaseCopyError(Exception):
    """La copie cohérente de la base (ou son chiffrement) a échoué."""


class BackupRejectedError(Exception):
    """Copie refusée à la restauration (altérée, illisible, absente) ; la base actuelle est intacte."""


class DecryptionError(BackupRejectedError):
    """La clé fournie ne déchiffre pas la copie."""


@dataclass(frozen=True, slots=True)
class StoredObject:
    key: str
    size: int


class BackupStorage(Protocol):
    """Stockage distant des copies chiffrées (S3 compatible). Lève :class:`StorageError`."""

    def put(self, key: str, source: Path, metadata: Mapping[str, str]) -> None: ...

    def list(self, prefix: str) -> list[StoredObject]: ...

    def get(self, key: str, destination: Path) -> dict[str, str]:
        """Télécharge l'objet dans ``destination`` et renvoie ses métadonnées."""
        ...

    def delete(self, key: str) -> None: ...


class Encryptor(Protocol):
    def encrypt(self, source: Path, destination: Path) -> None:
        """Chiffre ``source`` vers ``destination`` ; lève :class:`DatabaseCopyError`."""
        ...


class Decryptor(Protocol):
    def decrypt(self, source: Path, destination: Path) -> None:
        """Déchiffre ``source`` vers ``destination`` ; lève :class:`DecryptionError`."""
        ...


class BackupDatabase(Protocol):
    """Fichier de la base vu par la sauvegarde et la restauration."""

    def work_dir(self) -> Path:
        """Dossier de travail sur le même volume que la base (fichiers temporaires)."""
        ...

    def snapshot(self, destination: Path) -> str | None:
        """Copie cohérente vers ``destination`` ; renvoie sa révision (lève :class:`DatabaseCopyError`)."""
        ...

    def validate(self, candidate: Path) -> str | None:
        """Vérifie intégrité et révision connue du code ; renvoie la révision.

        Lève :class:`BackupRejectedError` (illisible, altérée, étrangère ou plus récente que le code).
        """
        ...

    def local_backup(self, name: str) -> Path:
        """Copie locale de ``backups/`` désignée par son nom ; lève :class:`BackupRejectedError`."""
        ...

    def install(self, candidate: Path, stamp: str) -> Path | None:
        """Met la base actuelle de côté (``pre-restore-<stamp>``) puis la remplace par ``candidate``.

        Renvoie le chemin de la copie mise de côté (``None`` s'il n'y avait pas de base).
        """
        ...
