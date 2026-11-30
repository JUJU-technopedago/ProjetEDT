"""Cas d'usage de la sauvegarde distante : sauvegarder, purger, restaurer (story 1.5).

Objet distant : ``<préfixe>edt-<AAAAMMJJTHHMMSSZ>-<révision>.sqlite.age``, chiffré (age),
avec la métadonnée ``sha256`` de la copie en clair. Aucun fichier en clair ne reste
après l'envoi ; la restauration vérifie l'empreinte, l'intégrité et la révision avant
de remplacer la base (l'ancienne est mise de côté).
"""

from __future__ import annotations

import hashlib
import logging
import re
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import NoReturn

from edt.domain.codes import Code
from edt.domain.ports import (
    BackupDatabase,
    BackupRejectedError,
    BackupStorage,
    Clock,
    DatabaseCopyError,
    Decryptor,
    Encryptor,
    StorageError,
    StoredObject,
)

logger = logging.getLogger("edt.backup")

STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
# Mise de côté avant restauration : deux restaurations dans la même seconde ne s'écrasent pas.
SET_ASIDE_STAMP_FORMAT = "%Y%m%dT%H%M%S%fZ"
# Au démarrage du démon : sauvegarde immédiate si la plus récente est plus vieille.
CATCH_UP_AFTER = timedelta(hours=24)
NAME_PATTERN = re.compile(r"^edt-(?P<stamp>\d{8}T\d{6}Z)-(?P<revision>[^/]+)\.sqlite\.age$")
# 3 essais d'envoi au total : le 2e 1 minute après le 1er, le 3e 5 minutes après le 2e.
RETRY_DELAYS: tuple[float, ...] = (60.0, 300.0)
SHA256_METADATA = "sha256"


class BackupFailedError(Exception):
    """Sauvegarde non faite ; ``code`` vient du registre (déjà journalisé)."""

    def __init__(self, code: Code, reason: str) -> None:
        super().__init__(reason)
        self.code = code


def object_key(prefix: str, now: datetime, revision: str | None) -> str:
    return f"{prefix}edt-{now.astimezone(UTC).strftime(STAMP_FORMAT)}-{revision or 'aucune'}.sqlite.age"


def object_time(prefix: str, key: str) -> datetime | None:
    """Horodatage tiré du nom ; ``None`` pour un objet qui n'est pas une sauvegarde."""
    if not key.startswith(prefix):
        return None
    match = NAME_PATTERN.match(key[len(prefix) :])
    if match is None:
        return None
    try:
        return datetime.strptime(match["stamp"], STAMP_FORMAT).replace(tzinfo=UTC)
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class RemoteBackup:
    key: str
    size: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class BackupResult:
    key: str
    size: int
    sha256: str
    duration_seconds: float


@dataclass(frozen=True, slots=True)
class RestoreResult:
    source: str
    revision: str | None
    sha256: str
    set_aside: Path | None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def list_remote(storage: BackupStorage, prefix: str) -> list[RemoteBackup]:
    """Sauvegardes du préfixe, de la plus ancienne à la plus récente (autres objets ignorés)."""
    found: list[RemoteBackup] = []
    for item in storage.list(prefix):
        created_at = object_time(prefix, item.key)
        if created_at is not None:
            found.append(RemoteBackup(item.key, item.size, created_at))
    return sorted(found, key=lambda b: (b.created_at, b.key))


def keys_to_purge(
    objects: Sequence[StoredObject], prefix: str, now: datetime, retention_days: int
) -> list[str]:
    """Sauvegardes de plus de ``retention_days`` jours, jamais la plus récente."""
    dated = sorted(
        ((t, o.key) for o in objects if (t := object_time(prefix, o.key)) is not None),
    )
    if not dated:
        return []
    latest_key = dated[-1][1]
    limit = now - timedelta(days=retention_days)
    return [key for created_at, key in dated if created_at < limit and key != latest_key]


class BackupService:
    def __init__(
        self,
        *,
        storage: BackupStorage,
        encryptor: Encryptor,
        database: BackupDatabase,
        clock: Clock,
        prefix: str,
        retention_days: int,
        sleep: Callable[[float], None] | None = None,
        retry_delays: Sequence[float] = RETRY_DELAYS,
    ) -> None:
        self._storage = storage
        self._encryptor = encryptor
        self._database = database
        self._clock = clock
        self._prefix = prefix
        self._retention_days = retention_days
        self._sleep = sleep or time.sleep
        self._retry_delays = tuple(retry_delays)

    def backup(self) -> BackupResult:
        """Copie cohérente, chiffrement, envoi (3 essais au plus). Lève :class:`BackupFailedError`."""
        started = time.monotonic()
        now = self._clock.now()
        with tempfile.TemporaryDirectory(prefix=".backup-", dir=self._work_dir()) as tmp:
            plain = Path(tmp) / "edt.sqlite"
            encrypted = Path(tmp) / "edt.sqlite.age"
            try:
                revision = self._database.snapshot(plain)
                digest = sha256_file(plain)
                self._encryptor.encrypt(plain, encrypted)
                size = encrypted.stat().st_size
            except (DatabaseCopyError, OSError) as exc:
                self._fail(Code.SAUVEGARDE_COPIE_ECHOUEE, "copie de la base impossible", exc)
            finally:
                # Le clair disparaît dès que la version chiffrée existe (ou que tout a échoué).
                plain.unlink(missing_ok=True)
            key = object_key(self._prefix, now, revision)
            self._send(key, encrypted, {SHA256_METADATA: digest})
        result = BackupResult(key, size, digest, round(time.monotonic() - started, 3))
        logger.info(
            "sauvegarde envoyee",
            extra={
                "object": key,
                "size": size,
                "sha256": digest,
                "duration_s": result.duration_seconds,
            },
        )
        return result

    def _work_dir(self) -> Path:
        try:
            return self._database.work_dir()
        except OSError as exc:
            self._fail(Code.SAUVEGARDE_COPIE_ECHOUEE, "dossier de travail inaccessible", exc)

    def _send(self, key: str, path: Path, metadata: dict[str, str]) -> None:
        attempts = 1 + len(self._retry_delays)
        for attempt in range(1, attempts + 1):
            try:
                self._storage.put(key, path, metadata)
                return
            except StorageError as exc:
                if attempt == attempts:
                    self._fail(
                        Code.SAUVEGARDE_ENVOI_ECHOUE,
                        "envoi de la sauvegarde impossible",
                        exc,
                        object=key,
                        attempts=attempts,
                    )
                delay = self._retry_delays[attempt - 1]
                logger.warning(
                    "envoi de la sauvegarde a reessayer",
                    extra={"object": key, "attempt": attempt, "retry_in_s": delay, "reason": str(exc)},
                )
                self._sleep(delay)

    def _fail(self, code: Code, event: str, exc: BaseException, **fields: object) -> NoReturn:
        logger.error(event, extra={"code": code.value, "reason": str(exc), **fields})
        raise BackupFailedError(code, str(exc)) from exc

    def purge(self) -> list[str]:
        """Supprime les sauvegardes trop anciennes ; lève :class:`BackupFailedError` si la purge échoue."""
        try:
            objects = self._storage.list(self._prefix)
            deleted: list[str] = []
            for key in keys_to_purge(objects, self._prefix, self._clock.now(), self._retention_days):
                self._storage.delete(key)
                deleted.append(key)
        except StorageError as exc:
            self._fail(Code.SAUVEGARDE_PURGE_ECHOUEE, "purge des sauvegardes impossible", exc)
        if deleted:
            logger.info("sauvegardes anciennes supprimees", extra={"objects": deleted})
        return deleted

    def run_cycle(self) -> BackupResult | None:
        """Sauvegarde puis, si elle a réussi, purge ; ne lève jamais. ``None`` si la sauvegarde a échoué."""
        result: BackupResult | None = None
        try:
            result = self.backup()
        except BackupFailedError:
            pass
        except Exception as exc:  # garde-fou : le démon ne doit jamais s'arrêter
            logger.exception(
                "sauvegarde impossible", extra={"code": Code.SAUVEGARDE_COPIE_ECHOUEE.value, "reason": str(exc)}
            )
        if result is None:
            # Sans copie du jour, la purge réduirait la rétention à chaque échec.
            logger.warning("purge non faite : la sauvegarde a echoue")
            return None
        self.purge_quietly()
        return result

    def purge_quietly(self) -> None:
        """Purge sans jamais lever (échec journalisé)."""
        try:
            self.purge()
        except BackupFailedError:
            pass
        except Exception as exc:
            logger.exception(
                "purge des sauvegardes impossible",
                extra={"code": Code.SAUVEGARDE_PURGE_ECHOUEE.value, "reason": str(exc)},
            )

    def needs_catch_up(self) -> bool:
        """Aucune sauvegarde distante, ou la plus récente a plus de 24 h ; ``False`` si la liste échoue."""
        try:
            backups = list_remote(self._storage, self._prefix)
        except Exception as exc:
            logger.warning("liste des sauvegardes impossible au demarrage", extra={"reason": str(exc)})
            return False
        return not backups or self._clock.now() - backups[-1].created_at > CATCH_UP_AFTER


def next_run(now: datetime, hour: int) -> datetime:
    """Prochaine occurrence (strictement future) de ``hour``:00 UTC."""
    now = now.astimezone(UTC)
    candidate = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate


def run_daemon(
    service: BackupService,
    clock: Clock,
    hour: int,
    sleep: Callable[[float], None] = time.sleep,
    cycles: int | None = None,
) -> None:
    """Attend ``hour`` (UTC), sauvegarde puis purge, recommence le lendemain ; ne s'arrête pas sur échec."""
    if service.needs_catch_up():
        logger.info("sauvegarde de rattrapage")
        service.run_cycle()
    done = 0
    while cycles is None or done < cycles:
        now = clock.now()
        target = next_run(now, hour)
        logger.info("prochaine sauvegarde", extra={"at": target.isoformat().replace("+00:00", "Z")})
        # Attente par tranches : une horloge qui saute (veille, NTP) est rattrapée.
        while (remaining := (target - clock.now()).total_seconds()) > 0:
            sleep(min(remaining, 3600.0))
        service.run_cycle()
        done += 1


class RestoreService:
    def __init__(
        self,
        *,
        database: BackupDatabase,
        clock: Clock,
        storage: BackupStorage | None = None,
        prefix: str = "",
    ) -> None:
        self._database = database
        self._clock = clock
        self._storage = storage
        self._prefix = prefix

    def _remote(self) -> BackupStorage:
        if self._storage is None:
            raise RuntimeError("stockage distant non configuré")
        return self._storage

    def list(self) -> list[RemoteBackup]:
        return list_remote(self._remote(), self._prefix)

    def latest_key(self) -> str:
        backups = self.list()
        if not backups:
            raise BackupRejectedError(f"Aucune sauvegarde sous le préfixe {self._prefix!r}.")
        return backups[-1].key

    def restore_remote(self, key: str, decryptor: Decryptor) -> RestoreResult:
        """Télécharge, déchiffre, vérifie puis installe ``key``. La base reste intacte en cas de refus."""
        if object_time(self._prefix, key) is None:
            raise BackupRejectedError(
                f"{key!r} n'est pas une sauvegarde du préfixe {self._prefix!r} "
                "(cf. deploy/restore --list)."
            )
        with tempfile.TemporaryDirectory(prefix=".restore-", dir=self._database.work_dir()) as tmp:
            encrypted = Path(tmp) / "copie.sqlite.age"
            plain = Path(tmp) / "copie.sqlite"
            metadata = self._remote().get(key, encrypted)
            expected = metadata.get(SHA256_METADATA, "").lower()
            if not expected:
                raise BackupRejectedError(f"{key} n'a pas de métadonnée sha256 : copie refusée.")
            decryptor.decrypt(encrypted, plain)
            encrypted.unlink(missing_ok=True)
            digest = sha256_file(plain)
            if digest != expected:
                raise BackupRejectedError(
                    f"Copie altérée : sha256 {digest} au lieu de {expected}. Rien n'a été restauré."
                )
            return self._install(key, plain, digest)

    def restore_local(self, name: str) -> RestoreResult:
        candidate = self._database.local_backup(name)
        return self._install(candidate.name, candidate, sha256_file(candidate))

    def _install(self, source: str, candidate: Path, digest: str) -> RestoreResult:
        revision = self._database.validate(candidate)
        stamp = self._clock.now().astimezone(UTC).strftime(SET_ASIDE_STAMP_FORMAT)
        set_aside = self._database.install(candidate, stamp)
        logger.info(
            "base restauree",
            extra={
                "source": source,
                "revision": revision or "aucune",
                "sha256": digest,
                "set_aside": set_aside.name if set_aside else None,
            },
        )
        return RestoreResult(source, revision, digest, set_aside)
