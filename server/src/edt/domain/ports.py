"""Ports du domaine : interfaces que les adaptateurs implémentent."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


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
    def count(self) -> int: ...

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


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password_hash: str, password: str) -> bool: ...

    def needs_rehash(self, password_hash: str) -> bool: ...


class Clock(Protocol):
    def now(self) -> datetime:
        """Instant présent, en UTC avec fuseau."""
        ...
