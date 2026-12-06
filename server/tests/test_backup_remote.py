"""Sauvegarde distante chiffrée et restauration (story 1.5).

Une ligne de la matrice par test : stockage en mémoire, horloge et attente factices,
vraie base SQLite et vrai chiffrement age. Le scénario « Restauration » complet
(conteneurs, MinIO, deploy/restore) est couvert par deploy/restore-test.sh.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import sqlite3
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from edt import cli
from edt.adapters.crypto.age import AgeDecryptor, AgeEncryptor, generate_keypair
from edt.adapters.db.backup import backup_before_migration
from edt.adapters.db.engine import create_sqlite_engine, upgrade_database
from edt.adapters.db.snapshot import SqliteBackupDatabase, read_revision
from edt.application.backup import (
    BackupFailedError,
    BackupService,
    RestoreService,
    keys_to_purge,
    next_run,
    object_key,
    run_daemon,
)
from edt.cli import main
from edt.domain.ports import BackupRejectedError, DecryptionError, StorageError, StoredObject
from tests.conftest import execute, query

NOW = datetime(2026, 11, 30, 2, 0, 0, tzinfo=UTC)
PREFIX = "edt/"
SECRET = "secret-de-test-ne-pas-journaliser"


class FakeClock:
    def __init__(self, now: datetime = NOW) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


class MemoryStorage:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, dict[str, str]]] = {}
        self.put_failures = 0  # nombre d'envois à faire échouer
        self.put_calls = 0
        self.fail_list = False

    def put(self, key: str, source: Path, metadata: Mapping[str, str]) -> None:
        self.put_calls += 1
        if self.put_failures:
            self.put_failures -= 1
            raise StorageError("stockage injoignable")
        self.objects[key] = (source.read_bytes(), dict(metadata))

    def list(self, prefix: str) -> list[StoredObject]:
        if self.fail_list:
            raise StorageError("liste refusée")
        return [StoredObject(k, len(v[0])) for k, v in self.objects.items() if k.startswith(prefix)]

    def get(self, key: str, destination: Path) -> dict[str, str]:
        if key not in self.objects:
            raise StorageError(f"{key} introuvable")
        data, metadata = self.objects[key]
        destination.write_bytes(data)
        return dict(metadata)

    def delete(self, key: str) -> None:
        del self.objects[key]


@pytest.fixture
def keys() -> tuple[str, str]:
    return generate_keypair()


@pytest.fixture
def db(database_path: Path) -> Path:
    engine = create_sqlite_engine(database_path)
    try:
        upgrade_database(engine)
    finally:
        engine.dispose()
    execute(
        database_path,
        "INSERT INTO account (username, password_hash, created_at) VALUES (?, ?, ?)",
        ("julien", "$argon2id$hash-origine", "2026-11-30T00:00:00"),
    )
    return database_path


@pytest.fixture
def storage() -> MemoryStorage:
    return MemoryStorage()


@pytest.fixture
def backup_env(monkeypatch: pytest.MonkeyPatch, keys: tuple[str, str], storage: MemoryStorage) -> MemoryStorage:
    """Variables EDT_BACKUP_* complètes ; la CLI utilise le stockage en mémoire."""
    for name, value in {
        "EDT_BACKUP_REGION": "fr-par",
        "EDT_BACKUP_BUCKET": "edt-sauvegardes",
        "EDT_BACKUP_ACCESS_KEY_ID": "AKIDTEST",
        "EDT_BACKUP_SECRET_ACCESS_KEY": SECRET,
        "EDT_BACKUP_RECIPIENT": keys[1],
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(cli, "_storage", lambda _settings: storage)
    monkeypatch.setattr("edt.application.backup.time.sleep", lambda _s: None)
    return storage


def _service(
    db: Path, storage: MemoryStorage, recipient: str, clock: FakeClock | None = None, sleeps: list | None = None
) -> BackupService:
    return BackupService(
        storage=storage,
        encryptor=AgeEncryptor(recipient),
        database=SqliteBackupDatabase(db),
        clock=clock or FakeClock(),
        prefix=PREFIX,
        retention_days=30,
        sleep=(sleeps.append if sleeps is not None else lambda _s: None),
    )


def _restorer(db: Path, storage: MemoryStorage) -> RestoreService:
    return RestoreService(
        database=SqliteBackupDatabase(db), clock=FakeClock(NOW + timedelta(hours=1)), storage=storage, prefix=PREFIX
    )


def _logs(capsys: pytest.CaptureFixture[str]) -> list[dict]:
    out = capsys.readouterr().out
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _password_hash(db: Path) -> str:
    return query(db, "SELECT password_hash FROM account")[0][0]


def _stored(name: str, days_old: float) -> StoredObject:
    return StoredObject(object_key(PREFIX, NOW - timedelta(days=days_old), "0001"), 10)


# --- Sauvegarde ------------------------------------------------------------------------


def test_sauvegarde_envoie_un_objet_chiffre_avec_son_empreinte(
    db: Path, backup_env: MemoryStorage, keys: tuple[str, str], capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    assert main(["backup", "run"]) == 0

    [(key, (data, metadata))] = backup_env.objects.items()
    assert key.startswith("edt/edt-") and key.endswith("-0008.sqlite.age")
    assert data.startswith(b"age-encryption.org/v1")
    assert b"hash-origine" not in data
    clair = tmp_path / "clair.sqlite"
    (tmp_path / "chiffre.age").write_bytes(data)
    AgeDecryptor(keys[0]).decrypt(tmp_path / "chiffre.age", clair)
    assert metadata == {"sha256": _sha(clair)}
    assert read_revision(clair) == "0008"
    # Aucun fichier en clair (ni chiffré) ne reste après l'envoi.
    assert list((db.parent / "backups").iterdir()) == []
    [info] = [e for e in _logs(capsys) if e["event"] == "sauvegarde envoyee"]
    assert info["level"] == "info" and info["object"] == key
    assert info["size"] == len(data) and "duration_s" in info


def test_nom_de_l_objet() -> None:
    assert object_key("edt/", NOW, "0001") == "edt/edt-20261130T020000Z-0001.sqlite.age"
    assert object_key("", NOW, None) == "edt-20261130T020000Z-aucune.sqlite.age"


# --- Envoi impossible ------------------------------------------------------------------


def test_envoi_impossible_trois_essais_puis_erreur(
    db: Path, storage: MemoryStorage, keys: tuple[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    storage.put_failures = 99
    sleeps: list[float] = []
    service = _service(db, storage, keys[1], sleeps=sleeps)

    with pytest.raises(BackupFailedError) as excinfo:
        service.backup()

    assert excinfo.value.code.value == "SAUVEGARDE_ENVOI_ECHOUE"
    assert storage.put_calls == 3
    assert sleeps == [60.0, 300.0]
    errors = [e for e in _logs(capsys) if e["level"] == "error"]
    assert [e["code"] for e in errors] == ["SAUVEGARDE_ENVOI_ECHOUE"]
    assert errors[0]["attempts"] == 3
    assert list((db.parent / "backups").iterdir()) == []


def test_envoi_reussi_au_deuxieme_essai(db: Path, storage: MemoryStorage, keys: tuple[str, str]) -> None:
    storage.put_failures = 1
    sleeps: list[float] = []

    _service(db, storage, keys[1], sleeps=sleeps).backup()

    assert len(storage.objects) == 1 and sleeps == [60.0]


def test_run_sort_en_erreur_si_l_envoi_echoue(
    db: Path, backup_env: MemoryStorage, capsys: pytest.CaptureFixture[str]
) -> None:
    backup_env.put_failures = 99

    assert main(["backup", "run"]) == 1

    assert "SAUVEGARDE_ENVOI_ECHOUE" in capsys.readouterr().err


def test_le_demon_continue_apres_un_echec(
    db: Path, storage: MemoryStorage, keys: tuple[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    clock = FakeClock(datetime(2026, 11, 30, 1, 30, tzinfo=UTC))
    storage.put_failures = 6  # rattrapage au démarrage puis 30/11 à 2 h : 3 essais chacun

    def sleep(seconds: float) -> None:
        clock.current += timedelta(seconds=seconds)

    service = _service(db, storage, keys[1], clock=clock)
    run_daemon(service, clock, hour=2, sleep=sleep, cycles=2)

    assert len(storage.objects) == 1
    [key] = storage.objects
    assert "20261201T020000Z" in key  # le lendemain, à 2 h UTC
    logs = _logs(capsys)
    codes = [e.get("code") for e in logs if e["level"] == "error"]
    assert codes == ["SAUVEGARDE_ENVOI_ECHOUE", "SAUVEGARDE_ENVOI_ECHOUE"]
    assert [e["event"] for e in logs].count("purge non faite : la sauvegarde a echoue") == 2


def test_pas_de_purge_apres_un_echec(db: Path, storage: MemoryStorage, keys: tuple[str, str]) -> None:
    vieux = _stored("v", 40).key
    storage.objects[vieux] = (b"x", {})
    storage.objects[_stored("r", 35).key] = (b"x", {})
    storage.put_failures = 99

    assert _service(db, storage, keys[1]).run_cycle() is None

    assert vieux in storage.objects


def test_run_ne_purge_pas_apres_un_echec(db: Path, backup_env: MemoryStorage) -> None:
    vieux = _stored("v", 40).key
    backup_env.objects[vieux] = (b"x", {})
    backup_env.objects[_stored("r", 35).key] = (b"x", {})
    backup_env.put_failures = 99

    assert main(["backup", "run"]) == 1

    assert vieux in backup_env.objects


@pytest.mark.parametrize(
    ("existantes", "rattrapage"),
    [([], True), ([25], True), ([23], False)],
)
def test_rattrapage_au_demarrage_du_demon(
    db: Path, storage: MemoryStorage, keys: tuple[str, str], existantes: list[int], rattrapage: bool
) -> None:
    clock = FakeClock(NOW + timedelta(hours=3))  # 5 h : prochaine heure prévue le lendemain
    for hours in existantes:
        storage.objects[object_key(PREFIX, clock.current - timedelta(hours=hours), "0001")] = (b"x", {})

    run_daemon(_service(db, storage, keys[1], clock=clock), clock, hour=2, sleep=lambda _s: None, cycles=0)

    assert storage.put_calls == (1 if rattrapage else 0)


def test_rattrapage_liste_impossible_le_demon_continue(
    db: Path, storage: MemoryStorage, keys: tuple[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    storage.fail_list = True
    clock = FakeClock(datetime(2026, 11, 30, 1, 30, tzinfo=UTC))

    def sleep(seconds: float) -> None:
        clock.current += timedelta(seconds=seconds)

    run_daemon(_service(db, storage, keys[1], clock=clock), clock, hour=2, sleep=sleep, cycles=1)

    assert storage.put_calls == 1  # seulement la sauvegarde prévue de 2 h
    assert any(e["level"] == "warning" for e in _logs(capsys))


def test_le_demon_survit_a_une_base_illisible(
    tmp_path: Path, storage: MemoryStorage, keys: tuple[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    service = _service(tmp_path / "absente.sqlite", storage, keys[1])

    assert service.run_cycle() is None

    codes = [e.get("code") for e in _logs(capsys) if e["level"] == "error"]
    assert codes == ["SAUVEGARDE_COPIE_ECHOUEE"]


@pytest.mark.parametrize(
    ("now", "attendu"),
    [
        (datetime(2026, 11, 30, 1, 59, tzinfo=UTC), datetime(2026, 11, 30, 2, 0, tzinfo=UTC)),
        (datetime(2026, 11, 30, 2, 0, tzinfo=UTC), datetime(2026, 12, 1, 2, 0, tzinfo=UTC)),
        (datetime(2026, 12, 31, 23, 0, tzinfo=UTC), datetime(2027, 1, 1, 2, 0, tzinfo=UTC)),
    ],
)
def test_prochaine_sauvegarde(now: datetime, attendu: datetime) -> None:
    assert next_run(now, 2) == attendu


# --- Purge -----------------------------------------------------------------------------


def test_purge_supprime_au_dela_de_la_retention() -> None:
    vieux, recent, dernier = _stored("v", 31), _stored("r", 29), _stored("d", 0)
    autre = StoredObject("edt/notes.txt", 3)

    assert keys_to_purge([vieux, recent, dernier, autre], PREFIX, NOW, 30) == [vieux.key]


def test_purge_garde_la_seule_copie_meme_vieille() -> None:
    seule = _stored("s", 40)

    assert keys_to_purge([seule], PREFIX, NOW, 30) == []


def test_purge_par_le_service(db: Path, storage: MemoryStorage, keys: tuple[str, str]) -> None:
    for days in (31, 29):
        storage.objects[_stored("x", days).key] = (b"x", {})
    storage.objects["edt/autre-chose"] = (b"x", {})
    storage.objects["ailleurs/edt-20200101T000000Z-0001.sqlite.age"] = (b"x", {})

    deleted = _service(db, storage, keys[1]).purge()

    assert deleted == [_stored("x", 31).key]
    assert _stored("x", 29).key in storage.objects
    assert "edt/autre-chose" in storage.objects
    assert "ailleurs/edt-20200101T000000Z-0001.sqlite.age" in storage.objects


def test_echec_de_purge_journalise_sauvegarde_reussie(
    db: Path, backup_env: MemoryStorage, capsys: pytest.CaptureFixture[str]
) -> None:
    backup_env.fail_list = True

    assert main(["backup", "run"]) == 0

    assert len(backup_env.objects) == 1
    errors = [e for e in _logs(capsys) if e["level"] == "error"]
    assert [e["code"] for e in errors] == ["SAUVEGARDE_PURGE_ECHOUEE"]


# --- Configuration ---------------------------------------------------------------------


def test_config_manquante_nomme_la_variable_sans_secret(
    db: Path, backup_env: MemoryStorage, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("EDT_BACKUP_BUCKET")

    assert main(["backup", "daemon"]) == 1

    captured = capsys.readouterr()
    assert "EDT_BACKUP_BUCKET" in captured.err
    assert SECRET not in captured.err + captured.out


# --- Restauration ----------------------------------------------------------------------


def _backup_then_modify(db: Path, storage: MemoryStorage, recipient: str) -> str:
    result = _service(db, storage, recipient).backup()
    execute(db, "UPDATE account SET password_hash = ?", ("$argon2id$hash-modifie",))
    return result.key


def test_restauration_distante_a_l_identique(db: Path, storage: MemoryStorage, keys: tuple[str, str]) -> None:
    key = _backup_then_modify(db, storage, keys[1])
    expected = storage.objects[key][1]["sha256"]
    (db.parent / "edt.sqlite-wal").write_bytes(b"wal perime")

    result = _restorer(db, storage).restore_remote(key, AgeDecryptor(keys[0]))

    assert _sha(db) == expected == result.sha256
    assert _password_hash(db) == "$argon2id$hash-origine"
    assert not (db.parent / "edt.sqlite-wal").exists()
    assert not (db.parent / "edt.sqlite-shm").exists()
    assert result.set_aside is not None
    assert result.set_aside.name == "pre-restore-20261130T030000000000Z.sqlite"
    assert _password_hash(result.set_aside) == "$argon2id$hash-modifie"
    # Rien d'autre que la copie mise de côté dans backups/ (temporaires supprimés).
    assert [p.name for p in (db.parent / "backups").iterdir()] == [result.set_aside.name]


def test_restauration_de_la_plus_recente_par_la_cli(
    db: Path, backup_env: MemoryStorage, keys: tuple[str, str], monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    backup_env.objects[_stored("x", 3).key] = (b"ancienne", {"sha256": "0" * 64})
    key = _backup_then_modify(db, backup_env, keys[1])
    monkeypatch.setattr("sys.stdin", io.StringIO(f"# created: test\n{keys[0]}\n"))

    assert main(["backup", "restore", "--latest", "--identity-stdin", "--yes"]) == 0

    assert _sha(db) == backup_env.objects[key][1]["sha256"]
    out = capsys.readouterr().out
    assert keys[0] not in out and SECRET not in out


def test_restauration_demande_confirmation(
    db: Path, backup_env: MemoryStorage, keys: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    key = _backup_then_modify(db, backup_env, keys[1])
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{keys[0]}\nnon\n"))

    assert main(["backup", "restore", key, "--identity-stdin"]) == 1

    assert _password_hash(db) == "$argon2id$hash-modifie"


def test_copie_alteree_sha256_refusee(db: Path, storage: MemoryStorage, keys: tuple[str, str]) -> None:
    key = _backup_then_modify(db, storage, keys[1])
    data, _metadata = storage.objects[key]
    storage.objects[key] = (data, {"sha256": "0" * 64})
    before = _sha(db)

    with pytest.raises(BackupRejectedError, match="sha256"):
        _restorer(db, storage).restore_remote(key, AgeDecryptor(keys[0]))

    assert _sha(db) == before
    assert list((db.parent / "backups").iterdir()) == []


def test_copie_alteree_integrity_check_refusee(
    db: Path, storage: MemoryStorage, keys: tuple[str, str], tmp_path: Path
) -> None:
    abime = tmp_path / "abime.sqlite"
    shutil.copyfile(db, abime)
    raw = bytearray(abime.read_bytes())
    page_size = int.from_bytes(raw[16:18], "big")
    for start in range(page_size, len(raw), page_size):
        raw[start : start + 8] = b"\x07" * 8  # en-têtes de pages b-tree invalides
    abime.write_bytes(bytes(raw))
    AgeEncryptor(keys[1]).encrypt(abime, tmp_path / "abime.age")
    key = object_key(PREFIX, NOW, "0001")
    storage.objects[key] = ((tmp_path / "abime.age").read_bytes(), {"sha256": _sha(abime)})
    before = _sha(db)

    with pytest.raises(BackupRejectedError):
        _restorer(db, storage).restore_remote(key, AgeDecryptor(keys[0]))

    assert _sha(db) == before


def test_mauvaise_cle_refusee(db: Path, storage: MemoryStorage, keys: tuple[str, str]) -> None:
    key = _backup_then_modify(db, storage, keys[1])
    before = _sha(db)
    autre_cle, _ = generate_keypair()

    with pytest.raises(DecryptionError, match="clé"):
        _restorer(db, storage).restore_remote(key, AgeDecryptor(autre_cle))

    assert _sha(db) == before
    assert list((db.parent / "backups").iterdir()) == []


def test_mauvaise_cle_par_la_cli_message_explicite(
    db: Path, backup_env: MemoryStorage, keys: tuple[str, str], monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    key = _backup_then_modify(db, backup_env, keys[1])
    autre_cle, _ = generate_keypair()
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{autre_cle}\n"))

    assert main(["backup", "restore", key, "--identity-stdin", "--yes"]) == 1

    err = capsys.readouterr().err
    assert "Restauration refusée" in err and "intacte" in err
    assert autre_cle not in err
    assert _password_hash(db) == "$argon2id$hash-modifie"


def test_copie_trop_recente_refusee(db: Path, storage: MemoryStorage, keys: tuple[str, str]) -> None:
    execute(db, "UPDATE alembic_version SET version_num = '9999'")
    key = _service(db, storage, keys[1]).backup().key
    assert key.endswith("-9999.sqlite.age")
    execute(db, "UPDATE alembic_version SET version_num = '0001'")
    before = _sha(db)

    with pytest.raises(BackupRejectedError, match="plus récente que ce code"):
        _restorer(db, storage).restore_remote(key, AgeDecryptor(keys[0]))

    assert _sha(db) == before


def test_objet_inconnu_refuse(db: Path, storage: MemoryStorage, keys: tuple[str, str]) -> None:
    with pytest.raises(BackupRejectedError):
        _restorer(db, storage).restore_remote("edt/autre-chose", AgeDecryptor(keys[0]))


def test_restauration_locale(
    db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    copie = backup_before_migration(db, "0001", now=NOW)
    execute(db, "UPDATE account SET password_hash = ?", ("$argon2id$hash-modifie",))

    # Ni variable EDT_BACKUP_* ni clé : inutiles pour une copie locale.
    assert main(["backup", "restore", "--local", copie.name, "--yes"]) == 0

    assert _sha(db) == _sha(copie)
    assert _password_hash(db) == "$argon2id$hash-origine"
    assert copie.is_file()  # la copie locale n'est pas consommée
    assert "pre-restore-" in capsys.readouterr().out


def test_restauration_locale_fichier_absent(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = _sha(db)

    assert main(["backup", "restore", "--local", "pre-migration-0001-absent.sqlite", "--yes"]) == 1

    assert "introuvable" in capsys.readouterr().err
    assert _sha(db) == before


def test_restauration_locale_hors_du_dossier_refusee(db: Path, tmp_path: Path) -> None:
    ailleurs = tmp_path / "ailleurs.sqlite"
    shutil.copyfile(db, ailleurs)

    with pytest.raises(BackupRejectedError):
        SqliteBackupDatabase(db).local_backup(str(ailleurs))


# --- Journaux --------------------------------------------------------------------------


def test_journaux_json_sans_cle_ni_secret_ni_donnees(
    db: Path, backup_env: MemoryStorage, keys: tuple[str, str], monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["backup", "run"]) == 0
    [key] = backup_env.objects
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{keys[0]}\n"))
    assert main(["backup", "restore", key, "--identity-stdin", "--yes"]) == 0
    assert main(["backup", "keygen"]) == 0

    out = capsys.readouterr().out
    json_lines = [line for line in out.splitlines() if line.startswith("{")]
    assert json_lines
    for line in json_lines:
        json.loads(line)
    journal = "\n".join(json_lines)
    for interdit in (keys[0], keys[1], SECRET, "AKIDTEST", "AGE-SECRET-KEY", "hash-origine", "julien"):
        assert interdit not in journal


def test_keygen_affiche_une_paire_utilisable(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    assert main(["backup", "keygen"]) == 0
    out = capsys.readouterr().out
    private = next(line for line in out.splitlines() if line.startswith("AGE-SECRET-KEY-1"))
    public = next(line for line in out.splitlines() if line.startswith("EDT_BACKUP_RECIPIENT=age1"))
    source = tmp_path / "a"
    source.write_bytes(b"donnees")
    AgeEncryptor(public.split("=", 1)[1]).encrypt(source, tmp_path / "a.age")
    AgeDecryptor(private).decrypt(tmp_path / "a.age", tmp_path / "b")
    assert (tmp_path / "b").read_bytes() == b"donnees"


def test_copie_coherente_avec_base_en_wal(db: Path, tmp_path: Path) -> None:
    connection = sqlite3.connect(db)
    try:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("UPDATE account SET password_hash = 'dans-le-wal'")
        connection.commit()
        # Connexion ouverte : la modification est encore dans le -wal.
        SqliteBackupDatabase(db).snapshot(tmp_path / "copie.sqlite")
    finally:
        connection.close()

    assert _password_hash(tmp_path / "copie.sqlite") == "dans-le-wal"




def test_base_etrangere_refusee(db: Path, tmp_path: Path) -> None:
    etrangere = tmp_path / "etrangere.sqlite"
    execute(etrangere, "CREATE TABLE t (a)")
    vide = tmp_path / "vide.sqlite"
    vide.write_bytes(b"")

    for candidate in (etrangere, vide):
        with pytest.raises(BackupRejectedError, match="pas une base de l'application"):
            SqliteBackupDatabase(db).validate(candidate)


def test_base_actuelle_corrompue_mise_de_cote_brute(db: Path, tmp_path: Path) -> None:
    bonne = tmp_path / "bonne.sqlite"
    SqliteBackupDatabase(db).snapshot(bonne)
    db.write_bytes(b"pas une base SQLite" * 300)
    (db.parent / "edt.sqlite-wal").write_bytes(b"wal")
    corrompue = db.read_bytes()

    set_aside = SqliteBackupDatabase(db).install(bonne, "20261130T030000000000Z")

    assert set_aside is not None and set_aside.read_bytes() == corrompue
    assert set_aside.with_name(set_aside.name + "-wal").read_bytes() == b"wal"
    assert _sha(db) == _sha(bonne)


def test_deux_mises_de_cote_dans_le_meme_instant(db: Path, tmp_path: Path) -> None:
    bonne = tmp_path / "bonne.sqlite"
    database = SqliteBackupDatabase(db)
    database.snapshot(bonne)

    premiere = database.install(bonne, "X")
    seconde = database.install(bonne, "X")

    assert premiere is not None and seconde is not None
    assert premiere != seconde and premiere.is_file() and seconde.is_file()


def test_restauration_erreur_systeme_message_clair(
    db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    copie = backup_before_migration(db, "0001", now=NOW)

    def disque_plein(*_args: object) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("edt.adapters.db.snapshot._fsync", disque_plein)

    assert main(["backup", "restore", "--local", copie.name, "--yes"]) == 1

    assert "Restauration impossible" in capsys.readouterr().err
