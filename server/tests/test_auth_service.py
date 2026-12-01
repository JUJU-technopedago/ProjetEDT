"""Cas d'usage de l'authentification, avec horloge et dépôts factices."""

from __future__ import annotations

import threading
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from edt.application.auth import (
    AccountAlreadyExistsError,
    AccountNotFoundError,
    AuthError,
    AuthService,
    hash_token,
)
from edt.domain.codes import Code
from edt.domain.ports import Account, AuthSession

PASSWORD = "cheval-agrafe-correct-batterie"
T0 = datetime(2026, 11, 29, 8, 0, tzinfo=UTC)
IP = "192.0.2.1"


class FakeClock:
    def __init__(self, now: datetime = T0) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current

    def advance(self, **kwargs: float) -> None:
        self.current += timedelta(**kwargs)


class FakeHasher:
    def hash(self, password: str) -> str:
        return f"hash:{password}"

    def verify(self, password_hash: str, password: str) -> bool:
        return password_hash == f"hash:{password}"

    def needs_rehash(self, password_hash: str) -> bool:
        return False


class FakeAccounts:
    def __init__(self) -> None:
        self.rows: dict[int, Account] = {}

    def count(self) -> int:
        return len(self.rows)

    def get_by_username(self, username: str) -> Account | None:
        return next((a for a in self.rows.values() if a.username == username), None)

    def add(self, username: str, password_hash: str, created_at: datetime) -> Account:
        account = Account(id=len(self.rows) + 1, username=username, password_hash=password_hash)
        self.rows[account.id] = account
        return account

    def update_password_hash(self, account_id: int, password_hash: str) -> None:
        self.rows[account_id] = replace(self.rows[account_id], password_hash=password_hash)


class FakeSessions:
    def __init__(self, accounts: FakeAccounts) -> None:
        self.accounts = accounts
        self.rows: dict[str, AuthSession] = {}

    def add(self, token_hash: str, account_id: int, expires_at: datetime, created_at: datetime) -> None:
        username = self.accounts.rows[account_id].username
        self.rows[token_hash] = AuthSession(token_hash, account_id, username, expires_at, created_at)

    def get(self, token_hash: str) -> AuthSession | None:
        return self.rows.get(token_hash)

    def touch(self, token_hash: str, expires_at: datetime, last_activity_at: datetime) -> None:
        self.rows[token_hash] = replace(
            self.rows[token_hash], expires_at=expires_at, last_activity_at=last_activity_at
        )

    def delete(self, token_hash: str) -> None:
        self.rows.pop(token_hash, None)

    def delete_all_for_account(self, account_id: int) -> None:
        self.rows = {k: v for k, v in self.rows.items() if v.account_id != account_id}

    def delete_expired(self, now: datetime) -> None:
        self.rows = {k: v for k, v in self.rows.items() if v.expires_at > now}


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def accounts() -> FakeAccounts:
    return FakeAccounts()


@pytest.fixture
def sessions(accounts: FakeAccounts) -> FakeSessions:
    return FakeSessions(accounts)


@pytest.fixture
def service(accounts: FakeAccounts, sessions: FakeSessions, clock: FakeClock) -> AuthService:
    return AuthService(accounts, sessions, FakeHasher(), clock, timedelta(hours=8))


@pytest.fixture
def with_account(service: AuthService) -> None:
    service.create_account("julien", PASSWORD)


def _code(exc_info: pytest.ExceptionInfo[AuthError]) -> Code:
    return exc_info.value.code


# --- Compte -----------------------------------------------------------------


def test_creation_du_compte_unique(service: AuthService, accounts: FakeAccounts) -> None:
    service.create_account("julien", PASSWORD)

    (account,) = accounts.rows.values()
    assert account.username == "julien"
    assert account.password_hash == f"hash:{PASSWORD}"


def test_identifiant_deja_pris(service: AuthService, with_account: None) -> None:
    with pytest.raises(AccountAlreadyExistsError):
        service.create_account("julien", PASSWORD)


def test_plusieurs_comptes(
    service: AuthService, accounts: FakeAccounts, with_account: None
) -> None:
    service.create_account("claire", PASSWORD)

    assert sorted(a.username for a in accounts.rows.values()) == ["claire", "julien"]


@pytest.mark.parametrize(
    ("password", "code"),
    [
        ("a" * 11, Code.MOT_DE_PASSE_TROP_COURT),
        ("qwerty123456", Code.MOT_DE_PASSE_TROP_COURANT),
        ("QWERTY123456", Code.MOT_DE_PASSE_TROP_COURANT),
    ],
)
def test_mot_de_passe_faible_refuse_rien_n_est_ecrit(
    service: AuthService, accounts: FakeAccounts, password: str, code: Code
) -> None:
    with pytest.raises(AuthError) as exc_info:
        service.create_account("julien", password)

    assert _code(exc_info) is code
    assert accounts.rows == {}


def test_reinitialisation_remplace_le_hash_et_supprime_les_sessions(
    service: AuthService, accounts: FakeAccounts, sessions: FakeSessions, with_account: None
) -> None:
    service.login("julien", PASSWORD, IP)
    service.login("julien", PASSWORD, IP)
    nouveau = "nouveau-mot-de-passe-solide"

    service.reset_password("julien", nouveau)

    assert accounts.get_by_username("julien").password_hash == f"hash:{nouveau}"
    assert sessions.rows == {}
    service.login("julien", nouveau, IP)


def test_reinitialisation_sans_compte_refusee(service: AuthService) -> None:
    with pytest.raises(AccountNotFoundError):
        service.reset_password("julien", PASSWORD)


def test_reinitialisation_avec_mot_de_passe_faible_ne_touche_a_rien(
    service: AuthService, accounts: FakeAccounts, sessions: FakeSessions, with_account: None
) -> None:
    service.login("julien", PASSWORD, IP)

    with pytest.raises(AuthError) as exc_info:
        service.reset_password("julien", "court")

    assert _code(exc_info) is Code.MOT_DE_PASSE_TROP_COURT
    assert accounts.get_by_username("julien").password_hash == f"hash:{PASSWORD}"
    assert len(sessions.rows) == 1


# --- Connexion et limitation --------------------------------------------------


def test_connexion_cree_une_session_dont_seul_le_hash_est_stocke(
    service: AuthService, sessions: FakeSessions, with_account: None
) -> None:
    new = service.login("julien", PASSWORD, IP)

    assert len(new.token) >= 43  # 32 octets en base64 url
    assert list(sessions.rows) == [hash_token(new.token)]
    assert new.expires_at == T0 + timedelta(hours=8)


def test_identifiants_faux(service: AuthService, with_account: None) -> None:
    for username, password in (("julien", "mauvais"), ("inconnu", PASSWORD)):
        with pytest.raises(AuthError) as exc_info:
            service.login(username, password, IP)
        assert _code(exc_info) is Code.IDENTIFIANTS_INCORRECTS


def test_cinq_echecs_bloquent_quinze_minutes(
    service: AuthService, clock: FakeClock, with_account: None
) -> None:
    for _ in range(5):
        with pytest.raises(AuthError):
            service.login("julien", "mauvais", IP)

    with pytest.raises(AuthError) as exc_info:
        service.login("julien", PASSWORD, IP)
    assert _code(exc_info) is Code.TROP_DE_TENTATIVES
    assert exc_info.value.params == {"wait_minutes": 15}

    clock.advance(minutes=10, seconds=30)
    with pytest.raises(AuthError) as exc_info:
        service.login("julien", PASSWORD, IP)
    assert exc_info.value.params == {"wait_minutes": 5}

    clock.advance(minutes=4, seconds=30)
    service.login("julien", PASSWORD, IP)


def test_echecs_hors_fenetre_de_quinze_minutes_ne_comptent_pas(
    service: AuthService, clock: FakeClock, with_account: None
) -> None:
    for _ in range(4):
        with pytest.raises(AuthError):
            service.login("julien", "mauvais", IP)
    clock.advance(minutes=15)
    with pytest.raises(AuthError) as exc_info:
        service.login("julien", "mauvais", IP)
    assert _code(exc_info) is Code.IDENTIFIANTS_INCORRECTS

    service.login("julien", PASSWORD, IP)


def test_une_connexion_reussie_remet_les_echecs_a_zero(
    service: AuthService, with_account: None
) -> None:
    for _ in range(4):
        with pytest.raises(AuthError):
            service.login("julien", "mauvais", IP)
    service.login("julien", PASSWORD, IP)
    for _ in range(4):
        with pytest.raises(AuthError) as exc_info:
            service.login("julien", "mauvais", IP)
        assert _code(exc_info) is Code.IDENTIFIANTS_INCORRECTS


# --- Session ------------------------------------------------------------------


def test_sans_jeton_ou_jeton_inconnu(service: AuthService) -> None:
    for token in (None, "", "inconnu"):
        with pytest.raises(AuthError) as exc_info:
            service.authenticate(token)
        assert _code(exc_info) is Code.NON_AUTHENTIFIE


def test_glissement_de_l_echeance(
    service: AuthService, clock: FakeClock, sessions: FakeSessions, with_account: None
) -> None:
    new = service.login("julien", PASSWORD, IP)
    clock.advance(hours=7)

    info = service.authenticate(new.token)

    assert info.username == "julien"
    assert info.expires_at == T0 + timedelta(hours=15)
    stored = sessions.rows[hash_token(new.token)]
    assert stored.expires_at == info.expires_at
    assert stored.last_activity_at == clock.current


def test_session_expiree_supprimee(
    service: AuthService, clock: FakeClock, sessions: FakeSessions, with_account: None
) -> None:
    new = service.login("julien", PASSWORD, IP)
    clock.advance(hours=8)

    with pytest.raises(AuthError) as exc_info:
        service.authenticate(new.token)

    assert _code(exc_info) is Code.SESSION_EXPIREE
    assert sessions.rows == {}
    with pytest.raises(AuthError) as exc_info:
        service.authenticate(new.token)
    assert _code(exc_info) is Code.NON_AUTHENTIFIE


def test_deconnexion(service: AuthService, sessions: FakeSessions, with_account: None) -> None:
    new = service.login("julien", PASSWORD, IP)
    other = service.login("julien", PASSWORD, IP)

    service.logout(hash_token(new.token))

    assert list(sessions.rows) == [hash_token(other.token)]


# --- Revue : limitation par IP, plafond global, essais parallèles ----------------


def test_le_blocage_d_une_adresse_n_empeche_pas_une_autre(
    service: AuthService, with_account: None
) -> None:
    for _ in range(5):
        with pytest.raises(AuthError):
            service.login("julien", "mauvais", "192.0.2.66")
    with pytest.raises(AuthError) as exc_info:
        service.login("julien", PASSWORD, "192.0.2.66")
    assert _code(exc_info) is Code.TROP_DE_TENTATIVES

    service.login("julien", PASSWORD, "198.51.100.7")


def test_plafond_global_de_cinquante_echecs_bloque_toutes_les_connexions(
    service: AuthService, clock: FakeClock, with_account: None
) -> None:
    for i in range(50):
        with pytest.raises(AuthError) as exc_info:
            service.login("julien", "mauvais", f"10.0.{i // 4}.{i % 4}")
        assert _code(exc_info) is Code.IDENTIFIANTS_INCORRECTS

    with pytest.raises(AuthError) as exc_info:
        service.login("julien", PASSWORD, "203.0.113.9")
    assert _code(exc_info) is Code.TROP_DE_TENTATIVES
    assert exc_info.value.params == {"wait_minutes": 15}

    clock.advance(minutes=15)
    service.login("julien", PASSWORD, "203.0.113.9")


def test_cinq_echecs_avec_identifiant_inconnu_bloquent_aussi(
    service: AuthService, with_account: None
) -> None:
    for _ in range(5):
        with pytest.raises(AuthError):
            service.login("inconnu", PASSWORD, IP)

    with pytest.raises(AuthError) as exc_info:
        service.login("julien", PASSWORD, IP)
    assert _code(exc_info) is Code.TROP_DE_TENTATIVES


class SlowHasher(FakeHasher):
    def __init__(self) -> None:
        self.verifications = 0
        self._lock = threading.Lock()

    def verify(self, password_hash: str, password: str) -> bool:
        with self._lock:
            self.verifications += 1
        time.sleep(0.05)
        return super().verify(password_hash, password)


def test_essais_paralleles_ne_depassent_pas_la_limite(
    accounts: FakeAccounts, sessions: FakeSessions, clock: FakeClock
) -> None:
    hasher = SlowHasher()
    service = AuthService(accounts, sessions, hasher, clock, timedelta(hours=8))
    service.create_account("julien", PASSWORD)
    depart = threading.Barrier(20)
    codes: list[Code] = []

    def essai() -> None:
        depart.wait()
        try:
            service.login("julien", "mauvais", IP)
        except AuthError as exc:
            codes.append(exc.code)

    threads = [threading.Thread(target=essai) for _ in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert 1 <= hasher.verifications <= 5
    assert codes.count(Code.IDENTIFIANTS_INCORRECTS) == hasher.verifications
    assert codes.count(Code.TROP_DE_TENTATIVES) == 20 - hasher.verifications


class RehashingHasher(FakeHasher):
    """Hache en ``hash:`` puis, une fois ``upgraded``, en ``hash2:`` (paramètres plus forts)."""

    def __init__(self) -> None:
        self.upgraded = False

    def hash(self, password: str) -> str:
        return f"hash2:{password}" if self.upgraded else f"hash:{password}"

    def verify(self, password_hash: str, password: str) -> bool:
        return password_hash in {f"hash:{password}", f"hash2:{password}"}

    def needs_rehash(self, password_hash: str) -> bool:
        return self.upgraded and not password_hash.startswith("hash2:")


def test_hash_obsolete_reecrit_avec_le_meme_mot_de_passe(
    accounts: FakeAccounts, sessions: FakeSessions, clock: FakeClock
) -> None:
    hasher = RehashingHasher()
    service = AuthService(accounts, sessions, hasher, clock, timedelta(hours=8))
    service.create_account("julien", PASSWORD)
    hasher.upgraded = True

    service.login("julien", PASSWORD, IP)

    assert accounts.get_by_username("julien").password_hash == f"hash2:{PASSWORD}"
    service.login("julien", PASSWORD, IP)


def test_connexion_purge_les_sessions_echues(
    service: AuthService, clock: FakeClock, sessions: FakeSessions, with_account: None
) -> None:
    ancienne = service.login("julien", PASSWORD, IP)
    clock.advance(hours=9)

    nouvelle = service.login("julien", PASSWORD, IP)

    assert list(sessions.rows) == [hash_token(nouvelle.token)]
    assert hash_token(ancienne.token) not in sessions.rows


def test_connexion_remplace_la_session_du_cookie(
    service: AuthService, sessions: FakeSessions, with_account: None
) -> None:
    ancienne = service.login("julien", PASSWORD, IP)

    nouvelle = service.login("julien", PASSWORD, IP, replaces_token=ancienne.token)

    assert list(sessions.rows) == [hash_token(nouvelle.token)]


def test_le_hash_factice_est_calcule_des_la_creation(
    accounts: FakeAccounts, sessions: FakeSessions, clock: FakeClock
) -> None:
    calls: list[str] = []

    class CountingHasher(FakeHasher):
        def hash(self, password: str) -> str:
            calls.append(password)
            return super().hash(password)

    AuthService(accounts, sessions, CountingHasher(), clock, timedelta(hours=8))

    assert len(calls) == 1
