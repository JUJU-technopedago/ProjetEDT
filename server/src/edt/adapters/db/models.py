"""Modèles SQLAlchemy ; le schéma n'évolue que par les migrations Alembic."""

from __future__ import annotations

from datetime import UTC, datetime
from datetime import date as date_type
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class UTCDateTime(TypeDecorator[datetime]):
    """Horodatage UTC : stocké sans fuseau, relu avec ``tzinfo=UTC``."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("horodatage sans fuseau")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class AccountRow(Base):
    __tablename__ = "account"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class AuthSessionRow(Base):
    __tablename__ = "auth_session"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("account.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    last_activity_at: Mapped[datetime] = mapped_column(UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


# --- Établissements (story 1.6) ---------------------------------------------------------
# Toute table métier porte ``establishment_id`` (non nul, FK vers ``establishment``) :
# vérifié par ``tests/test_establishments.py``.


class EstablishmentRow(Base):
    __tablename__ = "establishment"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="name_not_empty"),
        CheckConstraint(
            "overtime_threshold_pct BETWEEN 0 AND 100", name="overtime_threshold_pct_range"
        ),
        CheckConstraint("time_step_minutes IN (30, 60)", name="time_step_minutes_allowed"),
        CheckConstraint(
            "date_input_format IN ('DD/MM/YYYY', 'YYYY/MM/DD')", name="date_input_format_allowed"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    # Réglages (story 2.1) : pays ISO 3166-1 alpha-2, nul tant que non réglé.
    country_code: Mapped[str | None] = mapped_column(String(2))
    holiday_zone: Mapped[str | None] = mapped_column(String(40))
    overtime_threshold_pct: Mapped[int] = mapped_column(Integer, server_default="0")
    # Pas de saisie des horaires (story 2.9) : 30 ou 60 minutes.
    time_step_minutes: Mapped[int] = mapped_column(Integer, server_default="30")
    # Format de saisie des dates (story 2.11) : ``DD/MM/YYYY`` ou ``YYYY/MM/DD``.
    date_input_format: Mapped[str] = mapped_column(Text, server_default="DD/MM/YYYY")
    # PNG seul ; jamais chargé avec la ligne (cf. ``SqlEstablishmentRepository.get_logo``).
    logo_png: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


class AccountEstablishmentRow(Base):
    """Appartenance d'un compte à un établissement."""

    __tablename__ = "account_establishment"

    account_id: Mapped[int] = mapped_column(
        ForeignKey("account.id", ondelete="CASCADE"), primary_key=True
    )
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE"), primary_key=True, index=True
    )


# --- Salles (story 2.2) -----------------------------------------------------------------


class RoomRow(Base):
    """Salle ; ``name_key`` (casse et accents ignorés) est unique dans l'établissement.

    ``AUTOINCREMENT`` : un id n'est jamais réattribué, « Annuler » une suppression recrée
    la salle avec le même id.
    """

    __tablename__ = "room"
    __table_args__ = (
        UniqueConstraint("establishment_id", "name_key"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_empty"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(40))
    name_key: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


# --- Types de cours (story 2.3) ---------------------------------------------------------


class CourseTypeRow(Base):
    """Type de cours ; ``name_key`` (casse et accents ignorés) est unique dans
    l'établissement. ``weekdays`` : jours ISO triés, séparés par des virgules (``"1,2,5"``).

    ``AUTOINCREMENT`` : un id n'est jamais réattribué, « Annuler » une suppression recrée
    le type avec le même id.
    """

    __tablename__ = "course_type"
    __table_args__ = (
        UniqueConstraint("establishment_id", "name_key"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_empty"),
        CheckConstraint("length(weekdays) > 0", name="weekdays_not_empty"),
        CheckConstraint(
            "start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute",
            name="hours_range",
        ),
        CheckConstraint("session_weeks BETWEEN 1 AND 52", name="session_weeks_range"),
        CheckConstraint("planned_minutes BETWEEN 1 AND 60000", name="planned_minutes_range"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(40))
    name_key: Mapped[str] = mapped_column(String(160))
    weekdays: Mapped[str] = mapped_column(String(11))
    start_minute: Mapped[int] = mapped_column(Integer)
    end_minute: Mapped[int] = mapped_column(Integer)
    session_weeks: Mapped[int] = mapped_column(Integer)
    planned_minutes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


# --- Professeurs (story 2.4) ------------------------------------------------------------


class TeacherRow(Base):
    """Professeur ; aucun champ de coordonnées (NFR10, vérifié par les tests). Niveaux
    CECRL dans l'ordre, séparés par des virgules (``"A1,B1"`` ; préférés vides : ``""``).
    Archivé (``archived_at`` non nul), jamais supprimé (AD-14).

    ``AUTOINCREMENT`` : un id n'est jamais réattribué (il est affiché, « #57 »).
    """

    __tablename__ = "teacher"
    __table_args__ = (
        CheckConstraint("length(trim(first_name)) > 0", name="first_name_not_empty"),
        CheckConstraint("length(trim(last_name)) > 0", name="last_name_not_empty"),
        CheckConstraint("length(allowed_levels) > 0", name="allowed_levels_not_empty"),
        CheckConstraint("planned_minutes BETWEEN 60 AND 12000", name="planned_minutes_range"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE"), index=True
    )
    first_name: Mapped[str] = mapped_column(String(40))
    last_name: Mapped[str] = mapped_column(String(40))
    allowed_levels: Mapped[str] = mapped_column(String(17))
    preferred_levels: Mapped[str] = mapped_column(String(17))
    planned_minutes: Mapped[int] = mapped_column(Integer)
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


# --- Indisponibilités récurrentes (story 2.5) --------------------------------------------


class WeeklyUnavailabilityRow(Base):
    """Plage hebdomadaire continue où un professeur ne peut pas enseigner : jour ISO
    (1–6), début et fin en minutes (420–1320, multiples de 30). Supprimée avec le
    professeur (« Annuler » d'une création) ou l'établissement."""

    __tablename__ = "weekly_unavailability"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 1 AND 6", name="weekday_range"),
        CheckConstraint(
            "start_minute >= 420 AND end_minute <= 1320 AND end_minute > start_minute",
            name="minutes_range",
        ),
        CheckConstraint(
            "start_minute % 30 = 0 AND end_minute % 30 = 0", name="minutes_step"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teacher.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int] = mapped_column(Integer)
    start_minute: Mapped[int] = mapped_column(Integer)
    end_minute: Mapped[int] = mapped_column(Integer)


# --- Absences datées (story 2.7) ----------------------------------------------------------


class AbsenceRow(Base):
    """Absence datée d'un professeur, rattachée au professeur et jamais au mois :
    intervalle semi-ouvert ``[start_date start_minute, end_date end_minute)`` (AD-10),
    journée entière ``0 → 1440``. Aucun motif ni type (NFR10). Supprimée avec le professeur
    ou l'établissement, et à l'anonymisation du professeur.

    ``AUTOINCREMENT`` : un id n'est jamais réattribué, « Annuler » une suppression recrée
    l'absence avec le même id.
    """

    __tablename__ = "absence"
    __table_args__ = (
        CheckConstraint(
            "start_minute >= 0 AND start_minute < 1440 AND end_minute > 0 AND end_minute <= 1440",
            name="minutes_range",
        ),
        CheckConstraint("start_minute % 30 = 0 AND end_minute % 30 = 0", name="minutes_step"),
        CheckConstraint(
            "end_date > start_date OR (end_date = start_date AND end_minute > start_minute)",
            name="end_after_start",
        ),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teacher.id", ondelete="CASCADE"), index=True
    )
    start_date: Mapped[date_type] = mapped_column(Date)
    start_minute: Mapped[int] = mapped_column(Integer)
    end_date: Mapped[date_type] = mapped_column(Date)
    end_minute: Mapped[int] = mapped_column(Integer)


# --- Jours fériés (story 2.6) -------------------------------------------------------------


class HolidayLoadRow(Base):
    """Chargement des jours fériés d'une année, une seule fois par (établissement, pays,
    zone, année) : source qui a fourni les dates, date de consultation, et source officielle
    injoignable (``failed_source``) quand les dates sont celles du repli. ``holiday_zone``
    vaut ``""`` hors de la France (la contrainte d'unicité ignorerait un ``NULL``)."""

    __tablename__ = "holiday_load"
    __table_args__ = (
        UniqueConstraint("establishment_id", "country_code", "holiday_zone", "year"),
        CheckConstraint("year BETWEEN 2000 AND 2100", name="year_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    country_code: Mapped[str] = mapped_column(String(2))
    holiday_zone: Mapped[str] = mapped_column(String(40))
    year: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(40))
    consulted_at: Mapped[datetime] = mapped_column(UTCDateTime())
    failed_source: Mapped[str | None] = mapped_column(String(40))


class HolidayRow(Base):
    """Date chargée ; ``estimated`` : fête lunaire « à confirmer » ; ``kind`` : jour férié
    ou jour travaillé exceptionnel (story 2.10, nom vide permis). Supprimée avec son
    chargement (rechargement)."""

    __tablename__ = "holiday"
    __table_args__ = (
        UniqueConstraint("load_id", "date"),
        CheckConstraint(
            "kind = 'workday' OR length(trim(name)) > 0", name="name_not_empty"
        ),
        CheckConstraint("kind IN ('holiday', 'workday')", name="kind_known"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    load_id: Mapped[int] = mapped_column(ForeignKey("holiday_load.id", ondelete="CASCADE"))
    date: Mapped[date_type] = mapped_column(Date)
    name: Mapped[str] = mapped_column(String(200))
    estimated: Mapped[bool] = mapped_column(Boolean)
    kind: Mapped[str] = mapped_column(Text, server_default="holiday")


class HolidayOverrideRow(Base):
    """Correction manuelle, indexée par date, qui prime toujours sur le chargement :
    ``manual`` = ajout à la main (``add``) ; sinon correction de la date de la source
    ``date`` : ``delete``, ``correct`` (``new_date`` et ``name``) ou ``confirm``. Rangée sous
    le pays et la zone de l'établissement (``holiday_zone = ""`` hors de la France) : changer
    de pays repart d'une liste sans correction. ``name`` garde jusqu'à 200 caractères : un
    nom de la source repris tel quel peut dépasser la limite d'une saisie (80)."""

    __tablename__ = "holiday_override"
    __table_args__ = (
        UniqueConstraint("establishment_id", "country_code", "holiday_zone", "manual", "date"),
        CheckConstraint(
            "action IN ('add', 'delete', 'correct', 'confirm')", name="action_known"
        ),
        CheckConstraint("manual = (action = 'add')", name="manual_is_add"),
        CheckConstraint(
            "kind = 'workday' OR action NOT IN ('add', 'correct') OR length(trim(name)) > 0",
            name="name_required",
        ),
        CheckConstraint("(action = 'correct') = (new_date IS NOT NULL)", name="new_date_correct"),
        CheckConstraint("kind IN ('holiday', 'workday')", name="kind_known"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    country_code: Mapped[str] = mapped_column(String(2))
    holiday_zone: Mapped[str] = mapped_column(String(40))
    date: Mapped[date_type] = mapped_column(Date)
    manual: Mapped[bool] = mapped_column(Boolean)
    action: Mapped[str] = mapped_column(String(10))
    name: Mapped[str | None] = mapped_column(String(200))
    new_date: Mapped[date_type | None] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(Text, server_default="holiday")


# --- Mois de planification (story 3.1, AD-18) ---------------------------------------------
# Un mois copie à sa création les valeurs habituelles de l'établissement : il ne lit plus
# ensuite les tables de l'établissement (le nom des professeurs mis à part, qui suit
# l'anonymisation). Toutes ses tables sont supprimées avec lui.


class PlanningMonthRow(Base):
    """Mois civil ``AAAA-MM``, un par établissement ; seuil de dépassement copié ;
    ``manual_holidays`` : création confirmée sans chargement des jours fériés de l'année.
    Le statut n'est jamais stocké (calculé par le serveur)."""

    __tablename__ = "planning_month"
    __table_args__ = (
        UniqueConstraint("establishment_id", "month"),
        CheckConstraint("length(month) = 7", name="month_format"),
        CheckConstraint(
            "overtime_threshold_pct BETWEEN 0 AND 100", name="overtime_threshold_pct_range"
        ),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    month: Mapped[str] = mapped_column(String(7))
    overtime_threshold_pct: Mapped[int] = mapped_column(Integer)
    manual_holidays: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class SessionRow(Base):
    """Session d'un mois : un type de cours (``course_type_id`` mis à nul si le type est
    supprimé ensuite), son nom et ses horaires figés, ses dates de début et de fin."""

    __tablename__ = "session"
    __table_args__ = (
        UniqueConstraint("planning_month_id", "course_type_id"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_empty"),
        CheckConstraint("length(weekdays) > 0", name="weekdays_not_empty"),
        CheckConstraint(
            "start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute",
            name="hours_range",
        ),
        CheckConstraint("session_weeks BETWEEN 1 AND 52", name="session_weeks_range"),
        CheckConstraint("planned_minutes BETWEEN 1 AND 60000", name="planned_minutes_range"),
        CheckConstraint("end_date >= start_date", name="end_after_start"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    planning_month_id: Mapped[int] = mapped_column(
        ForeignKey("planning_month.id", ondelete="CASCADE")
    )
    course_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("course_type.id", ondelete="SET NULL")
    )
    name: Mapped[str] = mapped_column(String(40))
    weekdays: Mapped[str] = mapped_column(String(11))
    start_minute: Mapped[int] = mapped_column(Integer)
    end_minute: Mapped[int] = mapped_column(Integer)
    session_weeks: Mapped[int] = mapped_column(Integer)
    planned_minutes: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date_type] = mapped_column(Date)
    end_date: Mapped[date_type] = mapped_column(Date)


class MonthTeacherRow(Base):
    """Professeur actif copié dans le mois : présence, niveaux, volume. Le professeur n'est
    jamais supprimé (archivé, puis anonymisé, story 2.4) : sa ligne garde le mois lisible ;
    seul l'« Annuler » d'une création le supprimerait, refusé tant qu'un mois le copie
    (``NO ACTION``)."""

    __tablename__ = "month_teacher"
    __table_args__ = (
        UniqueConstraint("planning_month_id", "teacher_id"),
        CheckConstraint("length(allowed_levels) > 0", name="allowed_levels_not_empty"),
        CheckConstraint("planned_minutes BETWEEN 60 AND 12000", name="planned_minutes_range"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    planning_month_id: Mapped[int] = mapped_column(
        ForeignKey("planning_month.id", ondelete="CASCADE")
    )
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teacher.id"), index=True)
    present: Mapped[bool] = mapped_column(Boolean)
    allowed_levels: Mapped[str] = mapped_column(String(17))
    preferred_levels: Mapped[str] = mapped_column(String(17))
    planned_minutes: Mapped[int] = mapped_column(Integer)


class MonthUnavailabilityRow(Base):
    """Indisponibilité récurrente d'un professeur, propre au mois (mêmes règles que
    ``weekly_unavailability``)."""

    __tablename__ = "month_unavailability"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 1 AND 6", name="weekday_range"),
        CheckConstraint(
            "start_minute >= 420 AND end_minute <= 1320 AND end_minute > start_minute",
            name="minutes_range",
        ),
        CheckConstraint(
            "start_minute % 30 = 0 AND end_minute % 30 = 0", name="minutes_step"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    month_teacher_id: Mapped[int] = mapped_column(
        ForeignKey("month_teacher.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int] = mapped_column(Integer)
    start_minute: Mapped[int] = mapped_column(Integer)
    end_minute: Mapped[int] = mapped_column(Integer)


class MonthHolidayRow(Base):
    """Jour férié ou jour travaillé exceptionnel effectif du mois, copié à la création."""

    __tablename__ = "month_holiday"
    __table_args__ = (
        UniqueConstraint("planning_month_id", "date"),
        CheckConstraint("kind = 'workday' OR length(trim(name)) > 0", name="name_not_empty"),
        CheckConstraint("kind IN ('holiday', 'workday')", name="kind_known"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    establishment_id: Mapped[int] = mapped_column(
        ForeignKey("establishment.id", ondelete="CASCADE")
    )
    planning_month_id: Mapped[int] = mapped_column(
        ForeignKey("planning_month.id", ondelete="CASCADE")
    )
    date: Mapped[date_type] = mapped_column(Date)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(Text)
