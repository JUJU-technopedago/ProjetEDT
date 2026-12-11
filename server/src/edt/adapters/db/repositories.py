"""Dépôts SQLAlchemy des ports ``AccountRepository``, ``SessionRepository``,
``EstablishmentRepository``, ``RoomRepository``, ``CourseTypeRepository``,
``TeacherRepository`` (indisponibilités récurrentes comprises), ``AbsenceRepository``,
``HolidayRepository`` et ``MonthRepository``."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from edt.adapters.db.models import (
    AbsenceRow,
    AccountEstablishmentRow,
    AccountRow,
    AuthSessionRow,
    CourseTypeRow,
    EstablishmentRow,
    HolidayLoadRow,
    HolidayOverrideRow,
    HolidayRow,
    MonthHolidayRow,
    MonthTeacherRow,
    MonthUnavailabilityRow,
    PlanningMonthRow,
    RoomRow,
    SessionRow,
    TeacherRow,
    WeeklyUnavailabilityRow,
)
from edt.domain.absence import Absence, overlapping, sort_key
from edt.domain.course_types import CourseTypeFields
from edt.domain.establishment import (
    DEFAULT_DATE_INPUT_FORMAT,
    DEFAULT_TIME_STEP_MINUTES,
    EstablishmentSettings,
)
from edt.domain.holidays import HolidayLoad, HolidayOverride, SourceHoliday
from edt.domain.months import Month, MonthHolidaySnapshot, MonthSnapshot, parse_month
from edt.domain.teachers import TeacherFields, TeacherState
from edt.domain.unavailability import UnavailabilitySlot
from edt.domain.ports import (
    AbsenceNotFoundError,
    AbsenceOverlapError,
    Account,
    AuthSession,
    CourseType,
    CourseTypeNotFoundError,
    Establishment,
    EstablishmentMembers,
    MonthExistsError,
    MonthSession,
    MonthSummary,
    NameTakenError,
    PlanningMonth,
    RestoreConflictError,
    Room,
    RoomNotFoundError,
    Teacher,
    TeacherAbsence,
    TeacherActiveError,
    TeacherNotFoundError,
)


def _account(row: AccountRow) -> Account:
    return Account(id=row.id, username=row.username, password_hash=row.password_hash)


class SqlAccountRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    def get_by_username(self, username: str) -> Account | None:
        with self._sf() as s:
            row = s.scalar(select(AccountRow).where(AccountRow.username == username))
            return None if row is None else _account(row)

    def add(self, username: str, password_hash: str, created_at: datetime) -> Account:
        with self._sf.begin() as s:
            row = AccountRow(username=username, password_hash=password_hash, created_at=created_at)
            s.add(row)
            s.flush()
            return _account(row)

    def update_password_hash(self, account_id: int, password_hash: str) -> None:
        with self._sf.begin() as s:
            s.execute(
                update(AccountRow)
                .where(AccountRow.id == account_id)
                .values(password_hash=password_hash)
            )


class SqlSessionRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    def add(
        self,
        token_hash: str,
        account_id: int,
        expires_at: datetime,
        created_at: datetime,
    ) -> None:
        with self._sf.begin() as s:
            s.add(
                AuthSessionRow(
                    token_hash=token_hash,
                    account_id=account_id,
                    expires_at=expires_at,
                    last_activity_at=created_at,
                    created_at=created_at,
                )
            )

    def get(self, token_hash: str) -> AuthSession | None:
        with self._sf() as s:
            row = s.execute(
                select(AuthSessionRow, AccountRow.username)
                .join(AccountRow, AccountRow.id == AuthSessionRow.account_id)
                .where(AuthSessionRow.token_hash == token_hash)
            ).first()
            if row is None:
                return None
            session_row, username = row
            return AuthSession(
                token_hash=session_row.token_hash,
                account_id=session_row.account_id,
                username=username,
                expires_at=session_row.expires_at,
                last_activity_at=session_row.last_activity_at,
            )

    def touch(self, token_hash: str, expires_at: datetime, last_activity_at: datetime) -> None:
        with self._sf.begin() as s:
            s.execute(
                update(AuthSessionRow)
                .where(AuthSessionRow.token_hash == token_hash)
                .values(expires_at=expires_at, last_activity_at=last_activity_at)
            )

    def delete(self, token_hash: str) -> None:
        with self._sf.begin() as s:
            s.execute(delete(AuthSessionRow).where(AuthSessionRow.token_hash == token_hash))

    def delete_all_for_account(self, account_id: int) -> None:
        with self._sf.begin() as s:
            s.execute(delete(AuthSessionRow).where(AuthSessionRow.account_id == account_id))

    def delete_expired(self, now: datetime) -> None:
        with self._sf.begin() as s:
            s.execute(delete(AuthSessionRow).where(AuthSessionRow.expires_at <= now))


# Présence du logo, lue sans charger le BLOB (colonne différée).
_HAS_LOGO = EstablishmentRow.logo_png.is_not(None)


def _establishment(row: EstablishmentRow, has_logo: bool) -> Establishment:
    return Establishment(
        id=row.id,
        name=row.name,
        country_code=row.country_code,
        holiday_zone=row.holiday_zone,
        overtime_threshold_pct=row.overtime_threshold_pct,
        time_step_minutes=row.time_step_minutes,
        date_input_format=row.date_input_format,
        # Change à chaque envoi du logo (``updated_at`` est réécrit à chaque modification).
        logo_version=f"{row.updated_at:%Y%m%d%H%M%S%f}" if has_logo else None,
    )


class SqlEstablishmentRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    def add(self, name: str, created_at: datetime) -> Establishment:
        with self._sf.begin() as s:
            row = EstablishmentRow(
                name=name,
                created_at=created_at,
                updated_at=created_at,
                overtime_threshold_pct=0,
                time_step_minutes=DEFAULT_TIME_STEP_MINUTES,
                date_input_format=DEFAULT_DATE_INPUT_FORMAT,
            )
            s.add(row)
            s.flush()
            return _establishment(row, has_logo=False)

    def get(self, establishment_id: int) -> Establishment | None:
        with self._sf() as s:
            found = s.execute(
                select(EstablishmentRow, _HAS_LOGO).where(EstablishmentRow.id == establishment_id)
            ).first()
            return None if found is None else _establishment(*found)

    def list_with_members(self) -> list[EstablishmentMembers]:
        with self._sf() as s:
            rows = s.execute(
                select(EstablishmentRow, _HAS_LOGO).order_by(EstablishmentRow.id)
            ).all()
            members: dict[int, list[str]] = {row.id: [] for row, _ in rows}
            for establishment_id, username in s.execute(
                select(AccountEstablishmentRow.establishment_id, AccountRow.username)
                .join(AccountRow, AccountRow.id == AccountEstablishmentRow.account_id)
                .order_by(AccountRow.username)
            ):
                members[establishment_id].append(username)
            return [
                EstablishmentMembers(_establishment(row, has_logo), tuple(members[row.id]))
                for row, has_logo in rows
            ]

    def list_for_account(self, account_id: int) -> list[Establishment]:
        with self._sf() as s:
            rows = s.execute(
                select(EstablishmentRow, _HAS_LOGO)
                .join(
                    AccountEstablishmentRow,
                    AccountEstablishmentRow.establishment_id == EstablishmentRow.id,
                )
                .where(AccountEstablishmentRow.account_id == account_id)
            ).all()
            return [_establishment(row, has_logo) for row, has_logo in rows]

    def get_for_account(self, account_id: int, establishment_id: int) -> Establishment | None:
        with self._sf() as s:
            found = s.execute(
                select(EstablishmentRow, _HAS_LOGO)
                .join(
                    AccountEstablishmentRow,
                    AccountEstablishmentRow.establishment_id == EstablishmentRow.id,
                )
                .where(
                    AccountEstablishmentRow.account_id == account_id,
                    EstablishmentRow.id == establishment_id,
                )
            ).first()
            return None if found is None else _establishment(*found)

    def grant(self, account_id: int, establishment_id: int) -> bool:
        with self._sf.begin() as s:
            if s.get(AccountEstablishmentRow, (account_id, establishment_id)) is not None:
                return False
            s.add(AccountEstablishmentRow(account_id=account_id, establishment_id=establishment_id))
            return True

    def revoke(self, account_id: int, establishment_id: int) -> bool:
        with self._sf.begin() as s:
            result = s.execute(
                delete(AccountEstablishmentRow).where(
                    AccountEstablishmentRow.account_id == account_id,
                    AccountEstablishmentRow.establishment_id == establishment_id,
                )
            )
            return bool(result.rowcount)

    def update_settings(
        self,
        establishment_id: int,
        settings: EstablishmentSettings,
        updated_at: datetime,
    ) -> Establishment | None:
        with self._sf.begin() as s:
            result = s.execute(
                update(EstablishmentRow)
                .where(EstablishmentRow.id == establishment_id)
                .values(
                    name=settings.name,
                    country_code=settings.country_code,
                    holiday_zone=settings.holiday_zone,
                    overtime_threshold_pct=settings.overtime_threshold_pct,
                    time_step_minutes=settings.time_step_minutes,
                    date_input_format=settings.date_input_format,
                    updated_at=updated_at,
                )
            )
            if not result.rowcount:
                return None
        return self.get(establishment_id)

    def set_logo(self, establishment_id: int, png: bytes | None, updated_at: datetime) -> bool:
        with self._sf.begin() as s:
            result = s.execute(
                update(EstablishmentRow)
                .where(EstablishmentRow.id == establishment_id)
                .values(logo_png=png, updated_at=updated_at)
            )
            return bool(result.rowcount)

    def get_logo(self, establishment_id: int) -> bytes | None:
        with self._sf() as s:
            return s.scalar(
                select(EstablishmentRow.logo_png).where(EstablishmentRow.id == establishment_id)
            )


# --- Salles (story 2.2) -----------------------------------------------------------------


def _room(row: RoomRow) -> Room:
    return Room(id=row.id, name=row.name)


def _lock_for_write(s: Session) -> None:
    """Prend tout de suite le verrou d'écriture SQLite : les lectures qui suivent, dans la
    même transaction, voient un état qu'aucune autre écriture ne peut changer avant le
    commit (compare-and-set)."""
    s.execute(update(RoomRow).where(text("0")).values(id=RoomRow.id))


class SqlRoomRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    def list(self, establishment_id: int) -> list[Room]:
        with self._sf() as s:
            rows = s.scalars(
                select(RoomRow).where(RoomRow.establishment_id == establishment_id)
            ).all()
            return [_room(row) for row in rows]

    def count(self, establishment_id: int) -> int:
        with self._sf() as s:
            return s.scalar(
                select(func.count())
                .select_from(RoomRow)
                .where(RoomRow.establishment_id == establishment_id)
            ) or 0

    @staticmethod
    def _name_taken(
        s: Session, establishment_id: int, name_key: str, except_id: int | None = None
    ) -> bool:
        query = select(RoomRow.id).where(
            RoomRow.establishment_id == establishment_id, RoomRow.name_key == name_key
        )
        if except_id is not None:
            query = query.where(RoomRow.id != except_id)
        return s.scalar(query.limit(1)) is not None

    @staticmethod
    def _own(s: Session, establishment_id: int, room_id: int) -> RoomRow | None:
        row = s.get(RoomRow, room_id)
        return row if row is not None and row.establishment_id == establishment_id else None

    def add(self, establishment_id: int, name: str, name_key: str, now: datetime) -> Room:
        try:
            with self._sf.begin() as s:
                _lock_for_write(s)
                if self._name_taken(s, establishment_id, name_key):
                    raise NameTakenError(name)
                row = RoomRow(
                    establishment_id=establishment_id,
                    name=name,
                    name_key=name_key,
                    created_at=now,
                    updated_at=now,
                )
                s.add(row)
                s.flush()
                return _room(row)
        except IntegrityError:
            raise NameTakenError(name) from None

    def rename(
        self, establishment_id: int, room_id: int, name: str, name_key: str, now: datetime
    ) -> Room:
        try:
            with self._sf.begin() as s:
                _lock_for_write(s)
                row = self._own(s, establishment_id, room_id)
                if row is None:
                    raise RoomNotFoundError(room_id)
                if self._name_taken(s, establishment_id, name_key, except_id=room_id):
                    raise NameTakenError(name)
                if row.name != name:
                    row.name = name
                    row.name_key = name_key
                    row.updated_at = now
                s.flush()
                return _room(row)
        except IntegrityError:
            raise NameTakenError(name) from None

    def delete(self, establishment_id: int, room_id: int) -> Room:
        with self._sf.begin() as s:
            _lock_for_write(s)
            row = self._own(s, establishment_id, room_id)
            if row is None:
                raise RoomNotFoundError(room_id)
            room = _room(row)
            s.delete(row)
            return room

    def restore(
        self,
        establishment_id: int,
        room_id: int,
        expected: str | None,
        previous: tuple[str, str] | None,
        now: datetime,
    ) -> None:
        try:
            with self._sf.begin() as s:
                _lock_for_write(s)
                row = s.get(RoomRow, room_id)
                if row is not None and row.establishment_id != establishment_id:
                    raise RoomNotFoundError(room_id)
                if row is None and expected is None:
                    # Seul un id déjà attribué (salle supprimée) peut être recréé.
                    last = s.scalar(text("SELECT seq FROM sqlite_sequence WHERE name = 'room'"))
                    if last is None or room_id < 1 or room_id > last:
                        raise RoomNotFoundError(room_id)
                current = None if row is None else row.name
                if current != expected or (expected is None and previous is None):
                    raise RestoreConflictError(room_id)
                if previous is not None and self._name_taken(
                    s, establishment_id, previous[1], except_id=room_id
                ):
                    raise RestoreConflictError(room_id)
                if row is None:
                    assert previous is not None
                    s.add(
                        RoomRow(
                            id=room_id,
                            establishment_id=establishment_id,
                            name=previous[0],
                            name_key=previous[1],
                            created_at=now,
                            updated_at=now,
                        )
                    )
                elif previous is None:
                    s.delete(row)
                else:
                    row.name, row.name_key, row.updated_at = previous[0], previous[1], now
        except IntegrityError:
            raise RestoreConflictError(room_id) from None


# --- Types de cours (story 2.3) ---------------------------------------------------------


def _weekdays_text(weekdays: tuple[int, ...]) -> str:
    return ",".join(str(day) for day in weekdays)


def _course_type(row: CourseTypeRow) -> CourseType:
    return CourseType(
        id=row.id,
        name=row.name,
        weekdays=tuple(int(day) for day in row.weekdays.split(",")),
        start_minute=row.start_minute,
        end_minute=row.end_minute,
        session_weeks=row.session_weeks,
        planned_minutes=row.planned_minutes,
    )


def _write_fields(row: CourseTypeRow, fields: CourseTypeFields, name_key: str) -> None:
    row.name = fields.name
    row.name_key = name_key
    row.weekdays = _weekdays_text(fields.weekdays)
    row.start_minute = fields.start_minute
    row.end_minute = fields.end_minute
    row.session_weeks = fields.session_weeks
    row.planned_minutes = fields.planned_minutes


class SqlCourseTypeRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    def list(self, establishment_id: int) -> list[CourseType]:
        with self._sf() as s:
            rows = s.scalars(
                select(CourseTypeRow).where(CourseTypeRow.establishment_id == establishment_id)
            ).all()
            return [_course_type(row) for row in rows]

    def count(self, establishment_id: int) -> int:
        with self._sf() as s:
            return s.scalar(
                select(func.count())
                .select_from(CourseTypeRow)
                .where(CourseTypeRow.establishment_id == establishment_id)
            ) or 0

    @staticmethod
    def _name_taken(
        s: Session, establishment_id: int, name_key: str, except_id: int | None = None
    ) -> bool:
        query = select(CourseTypeRow.id).where(
            CourseTypeRow.establishment_id == establishment_id,
            CourseTypeRow.name_key == name_key,
        )
        if except_id is not None:
            query = query.where(CourseTypeRow.id != except_id)
        return s.scalar(query.limit(1)) is not None

    @staticmethod
    def _own(s: Session, establishment_id: int, course_type_id: int) -> CourseTypeRow | None:
        row = s.get(CourseTypeRow, course_type_id)
        return row if row is not None and row.establishment_id == establishment_id else None

    def add(
        self, establishment_id: int, fields: CourseTypeFields, name_key: str, now: datetime
    ) -> CourseType:
        try:
            with self._sf.begin() as s:
                _lock_for_write(s)
                if self._name_taken(s, establishment_id, name_key):
                    raise NameTakenError(fields.name)
                row = CourseTypeRow(establishment_id=establishment_id, created_at=now)
                _write_fields(row, fields, name_key)
                row.updated_at = now
                s.add(row)
                s.flush()
                return _course_type(row)
        except IntegrityError:
            raise NameTakenError(fields.name) from None

    def replace(
        self,
        establishment_id: int,
        course_type_id: int,
        fields: CourseTypeFields,
        name_key: str,
        now: datetime,
    ) -> CourseType:
        try:
            with self._sf.begin() as s:
                _lock_for_write(s)
                row = self._own(s, establishment_id, course_type_id)
                if row is None:
                    raise CourseTypeNotFoundError(course_type_id)
                if self._name_taken(s, establishment_id, name_key, except_id=course_type_id):
                    raise NameTakenError(fields.name)
                if _course_type(row).fields() != fields:
                    _write_fields(row, fields, name_key)
                    row.updated_at = now
                s.flush()
                return _course_type(row)
        except IntegrityError:
            raise NameTakenError(fields.name) from None

    def delete(self, establishment_id: int, course_type_id: int) -> CourseType:
        with self._sf.begin() as s:
            _lock_for_write(s)
            row = self._own(s, establishment_id, course_type_id)
            if row is None:
                raise CourseTypeNotFoundError(course_type_id)
            course_type = _course_type(row)
            s.delete(row)
            return course_type

    def restore(
        self,
        establishment_id: int,
        course_type_id: int,
        expected: CourseTypeFields | None,
        previous: tuple[CourseTypeFields, str] | None,
        now: datetime,
    ) -> None:
        try:
            with self._sf.begin() as s:
                _lock_for_write(s)
                row = s.get(CourseTypeRow, course_type_id)
                if row is not None and row.establishment_id != establishment_id:
                    raise CourseTypeNotFoundError(course_type_id)
                if row is None and expected is None:
                    # Seul un id déjà attribué (type supprimé) peut être recréé.
                    last = s.scalar(
                        text("SELECT seq FROM sqlite_sequence WHERE name = 'course_type'")
                    )
                    if last is None or course_type_id < 1 or course_type_id > last:
                        raise CourseTypeNotFoundError(course_type_id)
                current = None if row is None else _course_type(row).fields()
                if current != expected or (expected is None and previous is None):
                    raise RestoreConflictError(course_type_id)
                if previous is not None and self._name_taken(
                    s, establishment_id, previous[1], except_id=course_type_id
                ):
                    raise RestoreConflictError(course_type_id)
                if row is None:
                    assert previous is not None
                    row = CourseTypeRow(
                        id=course_type_id, establishment_id=establishment_id, created_at=now
                    )
                    _write_fields(row, *previous)
                    row.updated_at = now
                    s.add(row)
                elif previous is None:
                    s.delete(row)
                else:
                    _write_fields(row, *previous)
                    row.updated_at = now
        except IntegrityError:
            raise RestoreConflictError(course_type_id) from None


# --- Professeurs (story 2.4) ------------------------------------------------------------


def _levels_of(text_value: str) -> tuple[str, ...]:
    return tuple(level for level in text_value.split(",") if level)


def _teacher(
    row: TeacherRow, slots: tuple[UnavailabilitySlot, ...] = ()
) -> Teacher:
    return Teacher(
        id=row.id,
        first_name=row.first_name,
        last_name=row.last_name,
        allowed_levels=_levels_of(row.allowed_levels),
        preferred_levels=_levels_of(row.preferred_levels),
        planned_minutes=row.planned_minutes,
        archived=row.archived_at is not None,
        weekly_unavailability=slots,
    )


def _slots_by_teacher(
    s: Session, establishment_id: int, teacher_id: int | None = None
) -> dict[int, tuple[UnavailabilitySlot, ...]]:
    """Indisponibilités récurrentes de l'établissement (ou d'un professeur), triées par
    jour puis début, en une seule requête."""
    query = select(WeeklyUnavailabilityRow).where(
        WeeklyUnavailabilityRow.establishment_id == establishment_id
    )
    if teacher_id is not None:
        query = query.where(WeeklyUnavailabilityRow.teacher_id == teacher_id)
    query = query.order_by(
        WeeklyUnavailabilityRow.teacher_id,
        WeeklyUnavailabilityRow.weekday,
        WeeklyUnavailabilityRow.start_minute,
    )
    grouped: dict[int, list[UnavailabilitySlot]] = {}
    for row in s.scalars(query):
        grouped.setdefault(row.teacher_id, []).append(
            UnavailabilitySlot(row.weekday, row.start_minute, row.end_minute)
        )
    return {teacher_id: tuple(slots) for teacher_id, slots in grouped.items()}


def _write_teacher(row: TeacherRow, fields: TeacherFields) -> None:
    row.first_name = fields.first_name
    row.last_name = fields.last_name
    row.allowed_levels = ",".join(fields.allowed_levels)
    row.preferred_levels = ",".join(fields.preferred_levels)
    row.planned_minutes = fields.planned_minutes


def _write_state(row: TeacherRow, state: TeacherState, now: datetime) -> None:
    _write_teacher(row, state.fields)
    if state.archived != (row.archived_at is not None):
        row.archived_at = now if state.archived else None


class SqlTeacherRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    def list(self, establishment_id: int) -> list[Teacher]:
        with self._sf() as s:
            rows = s.scalars(
                select(TeacherRow).where(TeacherRow.establishment_id == establishment_id)
            ).all()
            slots = _slots_by_teacher(s, establishment_id)
            return [_teacher(row, slots.get(row.id, ())) for row in rows]

    def count_active(self, establishment_id: int) -> int:
        with self._sf() as s:
            return s.scalar(
                select(func.count())
                .select_from(TeacherRow)
                .where(
                    TeacherRow.establishment_id == establishment_id,
                    TeacherRow.archived_at.is_(None),
                )
            ) or 0

    @staticmethod
    def _own(s: Session, establishment_id: int, teacher_id: int) -> TeacherRow:
        row = s.get(TeacherRow, teacher_id)
        if row is None or row.establishment_id != establishment_id:
            raise TeacherNotFoundError(teacher_id)
        return row

    def add(self, establishment_id: int, fields: TeacherFields, now: datetime) -> Teacher:
        with self._sf.begin() as s:
            row = TeacherRow(
                establishment_id=establishment_id, archived_at=None, created_at=now, updated_at=now
            )
            _write_teacher(row, fields)
            s.add(row)
            s.flush()
            return _teacher(row)

    def replace(
        self, establishment_id: int, teacher_id: int, fields: TeacherFields, now: datetime
    ) -> Teacher:
        with self._sf.begin() as s:
            _lock_for_write(s)
            row = self._own(s, establishment_id, teacher_id)
            if _teacher(row).fields() != fields:
                _write_teacher(row, fields)
                row.updated_at = now
            s.flush()
            return _teacher(row)

    def set_archived(
        self, establishment_id: int, teacher_id: int, archived: bool, now: datetime
    ) -> Teacher:
        with self._sf.begin() as s:
            _lock_for_write(s)
            row = self._own(s, establishment_id, teacher_id)
            if (row.archived_at is not None) != archived:
                row.archived_at = now if archived else None
                row.updated_at = now
            s.flush()
            return _teacher(row)

    def anonymize(
        self,
        establishment_id: int,
        teacher_id: int,
        first_name: str,
        last_name: str,
        now: datetime,
    ) -> Teacher:
        with self._sf.begin() as s:
            _lock_for_write(s)
            row = self._own(s, establishment_id, teacher_id)
            if row.archived_at is None:
                raise TeacherActiveError(teacher_id)
            row.first_name, row.last_name = first_name, last_name
            # Absences datées : données personnelles, supprimées avec le nom (RGPD).
            s.execute(
                delete(AbsenceRow).where(
                    AbsenceRow.establishment_id == establishment_id,
                    AbsenceRow.teacher_id == teacher_id,
                )
            )
            row.updated_at = now
            s.flush()
            return _teacher(row)

    def replace_unavailability(
        self,
        establishment_id: int,
        teacher_id: int,
        slots: tuple[UnavailabilitySlot, ...],
        now: datetime,
    ) -> Teacher:
        with self._sf.begin() as s:
            _lock_for_write(s)
            row = self._own(s, establishment_id, teacher_id)
            if row.archived_at is not None:
                raise TeacherNotFoundError(teacher_id)
            current = _slots_by_teacher(s, establishment_id, teacher_id).get(teacher_id, ())
            if current != slots:
                s.execute(
                    delete(WeeklyUnavailabilityRow).where(
                        WeeklyUnavailabilityRow.establishment_id == establishment_id,
                        WeeklyUnavailabilityRow.teacher_id == teacher_id,
                    )
                )
                s.add_all(
                    WeeklyUnavailabilityRow(
                        establishment_id=establishment_id,
                        teacher_id=teacher_id,
                        weekday=slot.weekday,
                        start_minute=slot.start_minute,
                        end_minute=slot.end_minute,
                    )
                    for slot in slots
                )
                row.updated_at = now
            s.flush()
            return _teacher(row, slots)

    def restore(
        self,
        establishment_id: int,
        teacher_id: int,
        expected: TeacherState,
        previous: TeacherState | None,
        now: datetime,
    ) -> None:
        try:
            with self._sf.begin() as s:
                _lock_for_write(s)
                row = self._own(s, establishment_id, teacher_id)
                if _teacher(row).state() != expected:
                    raise RestoreConflictError(teacher_id)
                if previous is None:
                    # « Annuler » une création : seulement si rien n'a changé depuis.
                    if row.updated_at != row.created_at or row.archived_at is not None:
                        raise RestoreConflictError(teacher_id)
                    s.delete(row)
                else:
                    _write_state(row, previous, now)
                    row.updated_at = now
        except IntegrityError:
            raise RestoreConflictError(teacher_id) from None


# --- Absences datées (story 2.7) ----------------------------------------------------------


def _absence(row: AbsenceRow) -> TeacherAbsence:
    return TeacherAbsence(
        id=row.id,
        teacher_id=row.teacher_id,
        absence=Absence(row.start_date, row.start_minute, row.end_date, row.end_minute),
    )


def _write_absence(row: AbsenceRow, absence: Absence) -> None:
    row.start_date = absence.start_date
    row.start_minute = absence.start_minute
    row.end_date = absence.end_date
    row.end_minute = absence.end_minute


def _sorted_absences(rows: list[AbsenceRow]) -> list[TeacherAbsence]:
    return sorted(
        (_absence(row) for row in rows), key=lambda item: (*sort_key(item.absence), item.id)
    )


class SqlAbsenceRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    @staticmethod
    def _require_teacher(s: Session, establishment_id: int, teacher_id: int) -> None:
        row = s.get(TeacherRow, teacher_id)
        if row is None or row.establishment_id != establishment_id:
            raise TeacherNotFoundError(teacher_id)

    @staticmethod
    def _rows(s: Session, establishment_id: int, teacher_id: int) -> list[AbsenceRow]:
        return list(
            s.scalars(
                select(AbsenceRow).where(
                    AbsenceRow.establishment_id == establishment_id,
                    AbsenceRow.teacher_id == teacher_id,
                )
            )
        )

    @classmethod
    def _overlapping(
        cls,
        s: Session,
        establishment_id: int,
        teacher_id: int,
        absence: Absence,
        except_id: int | None = None,
    ) -> TeacherAbsence | None:
        """Première autre absence du professeur qui recouvre ``absence`` (lue sous le verrou
        d'écriture de l'appelant) ; l'absence ``except_id`` (modifiée) est exclue."""
        others = {
            row.id: _absence(row)
            for row in cls._rows(s, establishment_id, teacher_id)
            if row.id != except_id
        }
        hit = overlapping(((key, item.absence) for key, item in others.items()), absence)
        return None if hit is None else others[hit]

    @staticmethod
    def _own(s: Session, establishment_id: int, teacher_id: int, absence_id: int) -> AbsenceRow:
        row = s.get(AbsenceRow, absence_id)
        if row is None or row.establishment_id != establishment_id or row.teacher_id != teacher_id:
            raise AbsenceNotFoundError(absence_id)
        return row

    def list(self, establishment_id: int, teacher_id: int) -> list[TeacherAbsence]:
        with self._sf() as s:
            self._require_teacher(s, establishment_id, teacher_id)
            return _sorted_absences(self._rows(s, establishment_id, teacher_id))

    def list_for_establishment(self, establishment_id: int) -> list[TeacherAbsence]:
        with self._sf() as s:
            rows = s.scalars(
                select(AbsenceRow).where(AbsenceRow.establishment_id == establishment_id)
            ).all()
            return _sorted_absences(list(rows))

    def get(self, establishment_id: int, teacher_id: int, absence_id: int) -> TeacherAbsence:
        with self._sf() as s:
            self._require_teacher(s, establishment_id, teacher_id)
            return _absence(self._own(s, establishment_id, teacher_id, absence_id))

    def create(
        self, establishment_id: int, teacher_id: int, absence: Absence
    ) -> TeacherAbsence:
        with self._sf.begin() as s:
            _lock_for_write(s)
            self._require_teacher(s, establishment_id, teacher_id)
            existing = self._overlapping(s, establishment_id, teacher_id, absence)
            if existing is not None:
                raise AbsenceOverlapError(existing)
            row = AbsenceRow(establishment_id=establishment_id, teacher_id=teacher_id)
            _write_absence(row, absence)
            s.add(row)
            s.flush()
            return _absence(row)

    def update(
        self,
        establishment_id: int,
        teacher_id: int,
        absence_id: int,
        absence: Absence,
    ) -> TeacherAbsence:
        with self._sf.begin() as s:
            _lock_for_write(s)
            self._require_teacher(s, establishment_id, teacher_id)
            row = self._own(s, establishment_id, teacher_id, absence_id)
            existing = self._overlapping(
                s, establishment_id, teacher_id, absence, except_id=absence_id
            )
            if existing is not None:
                raise AbsenceOverlapError(existing)
            _write_absence(row, absence)
            s.flush()
            return _absence(row)

    def delete(self, establishment_id: int, teacher_id: int, absence_id: int) -> TeacherAbsence:
        with self._sf.begin() as s:
            _lock_for_write(s)
            self._require_teacher(s, establishment_id, teacher_id)
            row = self._own(s, establishment_id, teacher_id, absence_id)
            deleted = _absence(row)
            s.delete(row)
            return deleted

    def restore(
        self,
        establishment_id: int,
        teacher_id: int,
        absence_id: int,
        absence: Absence,
    ) -> None:
        try:
            with self._sf.begin() as s:
                _lock_for_write(s)
                self._require_teacher(s, establishment_id, teacher_id)
                row = s.get(AbsenceRow, absence_id)
                if row is not None:
                    if row.establishment_id != establishment_id or row.teacher_id != teacher_id:
                        raise AbsenceNotFoundError(absence_id)
                    raise RestoreConflictError(absence_id)
                # Seul un id déjà attribué (absence supprimée) peut être recréé.
                last = s.scalar(text("SELECT seq FROM sqlite_sequence WHERE name = 'absence'"))
                if last is None or absence_id < 1 or absence_id > last:
                    raise AbsenceNotFoundError(absence_id)
                if self._overlapping(s, establishment_id, teacher_id, absence) is not None:
                    raise RestoreConflictError(absence_id)
                restored = AbsenceRow(
                    id=absence_id, establishment_id=establishment_id, teacher_id=teacher_id
                )
                _write_absence(restored, absence)
                s.add(restored)
        except IntegrityError:
            raise RestoreConflictError(absence_id) from None


# --- Jours fériés (story 2.6) -------------------------------------------------------------


def _zone_key(holiday_zone: str | None) -> str:
    return holiday_zone or ""


def _override(row: HolidayOverrideRow) -> HolidayOverride:
    return HolidayOverride(
        date=row.date,
        manual=row.manual,
        action=row.action,
        name=row.name,
        new_date=row.new_date,
        kind=row.kind,
    )


class SqlHolidayRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    @staticmethod
    def _load_row(
        s: Session, establishment_id: int, country_code: str, holiday_zone: str | None, year: int
    ) -> HolidayLoadRow | None:
        return s.scalar(
            select(HolidayLoadRow).where(
                HolidayLoadRow.establishment_id == establishment_id,
                HolidayLoadRow.country_code == country_code,
                HolidayLoadRow.holiday_zone == _zone_key(holiday_zone),
                HolidayLoadRow.year == year,
            )
        )

    @staticmethod
    def _load(s: Session, row: HolidayLoadRow) -> HolidayLoad:
        holidays = s.scalars(
            select(HolidayRow).where(HolidayRow.load_id == row.id).order_by(HolidayRow.date)
        ).all()
        return HolidayLoad(
            country_code=row.country_code,
            holiday_zone=row.holiday_zone or None,
            year=row.year,
            source=row.source,
            consulted_at=row.consulted_at,
            failed_source=row.failed_source,
            holidays=tuple(
                SourceHoliday(h.date, h.name, h.estimated, h.kind) for h in holidays
            ),
        )

    def get_load(
        self, establishment_id: int, country_code: str, holiday_zone: str | None, year: int
    ) -> HolidayLoad | None:
        with self._sf() as s:
            row = self._load_row(s, establishment_id, country_code, holiday_zone, year)
            return None if row is None else self._load(s, row)

    def save_load(self, establishment_id: int, load: HolidayLoad, *, replace: bool) -> HolidayLoad:
        with self._sf.begin() as s:
            _lock_for_write(s)
            row = self._load_row(
                s, establishment_id, load.country_code, load.holiday_zone, load.year
            )
            if row is not None and not replace:
                return self._load(s, row)
            if row is not None:
                s.execute(delete(HolidayRow).where(HolidayRow.load_id == row.id))
            else:
                row = HolidayLoadRow(
                    establishment_id=establishment_id,
                    country_code=load.country_code,
                    holiday_zone=_zone_key(load.holiday_zone),
                    year=load.year,
                )
                s.add(row)
            row.source = load.source
            row.consulted_at = load.consulted_at
            row.failed_source = load.failed_source
            s.flush()
            s.add_all(
                HolidayRow(
                    establishment_id=establishment_id,
                    load_id=row.id,
                    date=holiday.date,
                    name=holiday.name,
                    estimated=holiday.estimated,
                    kind=holiday.kind,
                )
                for holiday in load.holidays
            )
            s.flush()
            return self._load(s, row)

    def list_overrides(
        self, establishment_id: int, country_code: str, holiday_zone: str | None, year: int
    ) -> list[HolidayOverride]:
        with self._sf() as s:
            rows = s.scalars(
                select(HolidayOverrideRow)
                .where(
                    HolidayOverrideRow.establishment_id == establishment_id,
                    HolidayOverrideRow.country_code == country_code,
                    HolidayOverrideRow.holiday_zone == _zone_key(holiday_zone),
                    HolidayOverrideRow.date >= date(year, 1, 1),
                    HolidayOverrideRow.date <= date(year, 12, 31),
                )
                .order_by(HolidayOverrideRow.date, HolidayOverrideRow.manual)
            ).all()
            return [_override(row) for row in rows]

    def apply_overrides(
        self,
        establishment_id: int,
        country_code: str,
        holiday_zone: str | None,
        remove: list[tuple[date, bool]],
        upsert: list[HolidayOverride],
    ) -> None:
        zone = _zone_key(holiday_zone)
        keys = {*remove, *((o.date, o.manual) for o in upsert)}
        with self._sf.begin() as s:
            _lock_for_write(s)
            for day, manual in keys:
                s.execute(
                    delete(HolidayOverrideRow).where(
                        HolidayOverrideRow.establishment_id == establishment_id,
                        HolidayOverrideRow.country_code == country_code,
                        HolidayOverrideRow.holiday_zone == zone,
                        HolidayOverrideRow.date == day,
                        HolidayOverrideRow.manual == manual,
                    )
                )
            s.flush()
            s.add_all(
                HolidayOverrideRow(
                    establishment_id=establishment_id,
                    country_code=country_code,
                    holiday_zone=zone,
                    date=o.date,
                    manual=o.manual,
                    action=o.action,
                    name=o.name,
                    new_date=o.new_date,
                    kind=o.kind,
                )
                for o in upsert
            )


# --- Mois de planification (story 3.1) ----------------------------------------------------


def _month_of(text_value: str) -> Month:
    month = parse_month(text_value)
    if month is None:
        raise ValueError(f"mois enregistré illisible : {text_value!r}")
    return month


def _month_session(row: SessionRow) -> MonthSession:
    return MonthSession(
        id=row.id,
        course_type_id=row.course_type_id,
        name=row.name,
        weekdays=tuple(int(day) for day in row.weekdays.split(",")),
        start_minute=row.start_minute,
        end_minute=row.end_minute,
        session_weeks=row.session_weeks,
        planned_minutes=row.planned_minutes,
        start_date=row.start_date,
        end_date=row.end_date,
    )


class SqlMonthRepository:
    """Le mois ne lit que ses propres tables (AD-18)."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    @staticmethod
    def _row(s: Session, establishment_id: int, month: Month) -> PlanningMonthRow | None:
        return s.scalar(
            select(PlanningMonthRow).where(
                PlanningMonthRow.establishment_id == establishment_id,
                PlanningMonthRow.month == str(month),
            )
        )

    @staticmethod
    def _read(s: Session, row: PlanningMonthRow) -> PlanningMonth:
        sessions = s.scalars(
            select(SessionRow)
            .where(SessionRow.planning_month_id == row.id)
            .order_by(SessionRow.id)
        ).all()
        teacher_count = s.scalar(
            select(func.count())
            .select_from(MonthTeacherRow)
            .where(MonthTeacherRow.planning_month_id == row.id)
        ) or 0
        holidays = s.scalars(
            select(MonthHolidayRow)
            .where(MonthHolidayRow.planning_month_id == row.id)
            .order_by(MonthHolidayRow.date)
        ).all()
        return PlanningMonth(
            id=row.id,
            month=_month_of(row.month),
            overtime_threshold_pct=row.overtime_threshold_pct,
            manual_holidays=row.manual_holidays,
            sessions=tuple(_month_session(session) for session in sessions),
            teacher_count=teacher_count,
            holidays=tuple(MonthHolidaySnapshot(h.date, h.name, h.kind) for h in holidays),
        )

    def list(self, establishment_id: int) -> list[MonthSummary]:
        with self._sf() as s:
            rows = s.execute(
                select(PlanningMonthRow.month, func.count(SessionRow.id))
                .outerjoin(SessionRow, SessionRow.planning_month_id == PlanningMonthRow.id)
                .where(PlanningMonthRow.establishment_id == establishment_id)
                .group_by(PlanningMonthRow.id)
                .order_by(PlanningMonthRow.month.desc())
            ).all()
            return [MonthSummary(_month_of(month), count) for month, count in rows]

    def exists(self, establishment_id: int, month: Month) -> bool:
        with self._sf() as s:
            return self._row(s, establishment_id, month) is not None

    def get(self, establishment_id: int, month: Month) -> PlanningMonth | None:
        with self._sf() as s:
            row = self._row(s, establishment_id, month)
            return None if row is None else self._read(s, row)

    def create(
        self, establishment_id: int, snapshot: MonthSnapshot, now: datetime
    ) -> PlanningMonth:
        try:
            with self._sf.begin() as s:
                _lock_for_write(s)
                if self._row(s, establishment_id, snapshot.month) is not None:
                    raise MonthExistsError(str(snapshot.month))
                row = PlanningMonthRow(
                    establishment_id=establishment_id,
                    month=str(snapshot.month),
                    overtime_threshold_pct=snapshot.overtime_threshold_pct,
                    manual_holidays=snapshot.manual_holidays,
                    created_at=now,
                )
                s.add(row)
                s.flush()
                s.add_all(
                    SessionRow(
                        establishment_id=establishment_id,
                        planning_month_id=row.id,
                        course_type_id=session.course_type_id,
                        name=session.name,
                        weekdays=_weekdays_text(session.weekdays),
                        start_minute=session.start_minute,
                        end_minute=session.end_minute,
                        session_weeks=session.session_weeks,
                        planned_minutes=session.planned_minutes,
                        start_date=session.start_date,
                        end_date=session.end_date,
                    )
                    for session in snapshot.sessions
                )
                for teacher in snapshot.teachers:
                    teacher_row = MonthTeacherRow(
                        establishment_id=establishment_id,
                        planning_month_id=row.id,
                        teacher_id=teacher.teacher_id,
                        present=teacher.present,
                        allowed_levels=",".join(teacher.allowed_levels),
                        preferred_levels=",".join(teacher.preferred_levels),
                        planned_minutes=teacher.planned_minutes,
                    )
                    s.add(teacher_row)
                    s.flush()
                    s.add_all(
                        MonthUnavailabilityRow(
                            establishment_id=establishment_id,
                            month_teacher_id=teacher_row.id,
                            weekday=slot.weekday,
                            start_minute=slot.start_minute,
                            end_minute=slot.end_minute,
                        )
                        for slot in teacher.unavailability
                    )
                s.add_all(
                    MonthHolidayRow(
                        establishment_id=establishment_id,
                        planning_month_id=row.id,
                        date=holiday.date,
                        name=holiday.name,
                        kind=holiday.kind,
                    )
                    for holiday in snapshot.holidays
                )
                s.flush()
                return self._read(s, row)
        except IntegrityError:
            # Course perdue contre une autre création du même mois ; sinon (professeur ou
            # type de cours disparu depuis l'instantané) l'erreur remonte telle quelle.
            if self.exists(establishment_id, snapshot.month):
                raise MonthExistsError(str(snapshot.month)) from None
            raise
