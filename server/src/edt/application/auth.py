"""Cas d'usage de l'authentification : comptes, connexion, session glissante."""

from __future__ import annotations

import hashlib
import math
import secrets
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from edt.domain.codes import Code
from edt.domain.password_policy import password_problem
from edt.domain.ports import Account, AccountRepository, Clock, PasswordHasher, SessionRepository

MAX_FAILURES_PER_IP = 5
MAX_FAILURES_TOTAL = 50
FAILURE_WINDOW = timedelta(minutes=15)
LOCKOUT = timedelta(minutes=15)
TOKEN_BYTES = 32


class AuthError(Exception):
    """Refus porté par un code du registre et ses paramètres."""

    def __init__(self, code: Code, params: dict[str, Any] | None = None) -> None:
        super().__init__(code.value)
        self.code = code
        self.params = params or {}


class AccountAlreadyExistsError(Exception):
    """Un compte porte déjà cet identifiant."""


class AccountNotFoundError(Exception):
    """Aucun compte ne porte cet identifiant."""


@dataclass(frozen=True, slots=True)
class NewSession:
    token: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class SessionInfo:
    token_hash: str
    account_id: int
    username: str
    expires_at: datetime


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class _Bucket:
    limit: int
    failures: list[datetime] = field(default_factory=list)
    in_flight: int = 0
    blocked_until: datetime | None = None

    def prune(self, now: datetime) -> None:
        self.failures = [f for f in self.failures if now - f < FAILURE_WINDOW]
        if self.blocked_until is not None and now >= self.blocked_until:
            self.blocked_until = None

    def wait_minutes(self, now: datetime) -> int | None:
        """Minutes d'attente si un nouvel essai dépasserait la limite, ``None`` sinon."""
        if self.blocked_until is not None:
            remaining = (self.blocked_until - now).total_seconds()
        elif len(self.failures) + self.in_flight >= self.limit:
            # Limite atteinte en comptant les essais en cours : estimation par la sortie
            # du plus ancien échec de la fenêtre (une minute s'il n'y a que des essais en cours).
            if self.failures:
                remaining = (min(self.failures) + FAILURE_WINDOW - now).total_seconds()
            else:
                remaining = 60.0
        else:
            return None
        return max(1, math.ceil(remaining / 60))

    def is_idle(self) -> bool:
        return not self.failures and not self.in_flight and self.blocked_until is None


class LoginThrottle:
    """Limite les échecs de connexion par adresse IP et au total, en mémoire (un seul worker).

    Chaque essai est réservé sous verrou avant la vérification du mot de passe et compte
    dans la limite tant qu'il est en cours : aucun essai parallèle ne passe la limite.
    """

    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._global = _Bucket(MAX_FAILURES_TOTAL)
        self._by_ip: dict[str, _Bucket] = {}

    def _buckets(self, client_ip: str) -> tuple[_Bucket, _Bucket]:
        bucket = self._by_ip.get(client_ip)
        if bucket is None:
            bucket = self._by_ip[client_ip] = _Bucket(MAX_FAILURES_PER_IP)
        return bucket, self._global

    def acquire(self, client_ip: str) -> None:
        """Réserve un essai ; ``TROP_DE_TENTATIVES`` si l'adresse ou le total est bloqué."""
        with self._lock:
            now = self._clock.now()
            buckets = self._buckets(client_ip)
            waits = []
            for bucket in buckets:
                bucket.prune(now)
                if (wait := bucket.wait_minutes(now)) is not None:
                    waits.append(wait)
            if waits:
                self._forget_if_idle(client_ip)
                raise AuthError(Code.TROP_DE_TENTATIVES, {"wait_minutes": max(waits)})
            for bucket in buckets:
                bucket.in_flight += 1

    def release(self, client_ip: str, success: bool) -> None:
        with self._lock:
            now = self._clock.now()
            ip_bucket, global_bucket = self._buckets(client_ip)
            for bucket in (ip_bucket, global_bucket):
                bucket.in_flight -= 1
                bucket.prune(now)
                if not success:
                    bucket.failures.append(now)
                    if len(bucket.failures) >= bucket.limit:
                        bucket.blocked_until = now + LOCKOUT
                        bucket.failures = []
            if success:
                ip_bucket.failures = []
            self._forget_if_idle(client_ip)

    def _forget_if_idle(self, client_ip: str) -> None:
        bucket = self._by_ip.get(client_ip)
        if bucket is not None and bucket.is_idle():
            del self._by_ip[client_ip]


class AuthService:
    def __init__(
        self,
        accounts: AccountRepository,
        sessions: SessionRepository,
        hasher: PasswordHasher,
        clock: Clock,
        session_ttl: timedelta,
    ) -> None:
        self._accounts = accounts
        self._sessions = sessions
        self._hasher = hasher
        self._clock = clock
        self._ttl = session_ttl
        self._throttle = LoginThrottle(clock)
        # Calculé d'avance : un identifiant inconnu coûte autant dès le premier essai.
        self._dummy_hash = hasher.hash(secrets.token_hex(16))

    # --- Compte -----------------------------------------------------------

    @staticmethod
    def _check_password(password: str) -> None:
        problem = password_problem(password)
        if problem is not None:
            code, params = problem
            raise AuthError(code, params)

    def create_account(self, username: str, password: str) -> None:
        """Crée un compte ; refuse si l'identifiant est déjà pris (story 1.6 : plusieurs comptes)."""
        if self._accounts.get_by_username(username) is not None:
            raise AccountAlreadyExistsError
        self._check_password(password)
        self._accounts.add(username, self._hasher.hash(password), self._clock.now())

    def reset_password(self, username: str, password: str) -> None:
        """Remplace le mot de passe et supprime toutes les sessions du compte."""
        account = self._accounts.get_by_username(username)
        if account is None:
            raise AccountNotFoundError
        self._check_password(password)
        self._accounts.update_password_hash(account.id, self._hasher.hash(password))
        self._sessions.delete_all_for_account(account.id)

    # --- Connexion --------------------------------------------------------

    def _expiry(self, now: datetime) -> datetime:
        return (now + self._ttl).replace(microsecond=0)

    def _verify(self, username: str, password: str) -> Account | None:
        account = self._accounts.get_by_username(username)
        if account is None:
            # Même coût qu'un vrai essai : pas d'indice sur l'existence du compte.
            self._hasher.verify(self._dummy_hash, password)
            return None
        return account if self._hasher.verify(account.password_hash, password) else None

    def login(
        self,
        username: str,
        password: str,
        client_ip: str,
        replaces_token: str | None = None,
    ) -> NewSession:
        """Ouvre une session ; ferme celle de ``replaces_token`` et purge les sessions échues."""
        self._throttle.acquire(client_ip)
        success = False
        try:
            account = self._verify(username, password)
            success = account is not None
        finally:
            self._throttle.release(client_ip, success)
        if account is None:
            raise AuthError(Code.IDENTIFIANTS_INCORRECTS)
        if self._hasher.needs_rehash(account.password_hash):
            self._accounts.update_password_hash(account.id, self._hasher.hash(password))

        now = self._clock.now()
        if replaces_token:
            self._sessions.delete(hash_token(replaces_token))
        self._sessions.delete_expired(now)
        token = secrets.token_urlsafe(TOKEN_BYTES)
        expires_at = self._expiry(now)
        self._sessions.add(hash_token(token), account.id, expires_at, now)
        return NewSession(token=token, expires_at=expires_at)

    def authenticate(self, token: str | None) -> SessionInfo:
        """Valide la session et repousse son échéance."""
        if not token:
            raise AuthError(Code.NON_AUTHENTIFIE)
        token_hash = hash_token(token)
        session = self._sessions.get(token_hash)
        if session is None:
            raise AuthError(Code.NON_AUTHENTIFIE)
        now = self._clock.now()
        if session.expires_at <= now:
            self._sessions.delete(token_hash)
            raise AuthError(Code.SESSION_EXPIREE)
        expires_at = self._expiry(now)
        self._sessions.touch(token_hash, expires_at, now)
        return SessionInfo(
            token_hash=token_hash,
            account_id=session.account_id,
            username=session.username,
            expires_at=expires_at,
        )

    def logout(self, token_hash: str) -> None:
        self._sessions.delete(token_hash)
