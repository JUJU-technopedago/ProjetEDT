"""Dépôts SQLAlchemy des ports ``AccountRepository``, ``SessionRepository`` et
``EstablishmentRepository``."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, sessionmaker

from edt.adapters.db.models import (
    AccountEstablishmentRow,
    AccountRow,
    AuthSessionRow,
    EstablishmentRow,
)
from edt.domain.ports import Account, AuthSession, Establishment, EstablishmentMembers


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


def _establishment(row: EstablishmentRow) -> Establishment:
    return Establishment(id=row.id, name=row.name)


class SqlEstablishmentRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._sf = session_factory

    def add(self, name: str, created_at: datetime) -> Establishment:
        with self._sf.begin() as s:
            row = EstablishmentRow(name=name, created_at=created_at)
            s.add(row)
            s.flush()
            return _establishment(row)

    def get(self, establishment_id: int) -> Establishment | None:
        with self._sf() as s:
            row = s.get(EstablishmentRow, establishment_id)
            return None if row is None else _establishment(row)

    def list_with_members(self) -> list[EstablishmentMembers]:
        with self._sf() as s:
            rows = s.scalars(select(EstablishmentRow).order_by(EstablishmentRow.id)).all()
            members: dict[int, list[str]] = {row.id: [] for row in rows}
            for establishment_id, username in s.execute(
                select(AccountEstablishmentRow.establishment_id, AccountRow.username)
                .join(AccountRow, AccountRow.id == AccountEstablishmentRow.account_id)
                .order_by(AccountRow.username)
            ):
                members[establishment_id].append(username)
            return [
                EstablishmentMembers(_establishment(row), tuple(members[row.id])) for row in rows
            ]

    def list_for_account(self, account_id: int) -> list[Establishment]:
        with self._sf() as s:
            rows = s.scalars(
                select(EstablishmentRow)
                .join(
                    AccountEstablishmentRow,
                    AccountEstablishmentRow.establishment_id == EstablishmentRow.id,
                )
                .where(AccountEstablishmentRow.account_id == account_id)
            ).all()
            return [_establishment(row) for row in rows]

    def get_for_account(self, account_id: int, establishment_id: int) -> Establishment | None:
        with self._sf() as s:
            row = s.scalar(
                select(EstablishmentRow)
                .join(
                    AccountEstablishmentRow,
                    AccountEstablishmentRow.establishment_id == EstablishmentRow.id,
                )
                .where(
                    AccountEstablishmentRow.account_id == account_id,
                    EstablishmentRow.id == establishment_id,
                )
            )
            return None if row is None else _establishment(row)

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
