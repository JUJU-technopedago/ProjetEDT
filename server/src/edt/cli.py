"""Ligne de commande ``edt``.

``edt create-account --username NOM [--reset] [--password-stdin]``
``edt create-establishment NOM`` · ``edt list-establishments``
``edt grant|revoke --username NOM --establishment ID``
``edt teachers list ÉTABLISSEMENT`` · ``edt teachers anonymize ÉTABLISSEMENT PROFESSEUR``
``edt backup run|daemon|list|keygen``
``edt backup restore (--latest | --local FICHIER | OBJET) [--identity FICHIER | --identity-stdin] [--yes]``

Le mot de passe est saisi deux fois sans écho (``getpass``) ou lu sur l'entrée
standard (``--password-stdin``) ; il n'est jamais accepté en argument ni journalisé.
"""

from __future__ import annotations

import argparse
import getpass
import signal
import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import timedelta

from edt.adapters.crypto.age import AgeDecryptor, AgeEncryptor, InvalidKeyError, generate_keypair
from edt.adapters.db.backup import MigrationBackupError
from edt.adapters.db.engine import (
    DatabaseNewerThanCodeError,
    create_session_factory,
    create_sqlite_engine,
    upgrade_database,
)
from edt.adapters.db.repositories import (
    SqlAbsenceRepository,
    SqlAccountRepository,
    SqlCourseTypeRepository,
    SqlEstablishmentRepository,
    SqlHolidayRepository,
    SqlRoomRepository,
    SqlSessionRepository,
    SqlTeacherRepository,
)
from edt.adapters.db.snapshot import SqliteBackupDatabase
from edt.adapters.holidays.registry import regions, supported_countries
from edt.adapters.images.logo import LogoImageConverter
from edt.adapters.security.argon2 import Argon2idPasswordHasher
from edt.adapters.storage.s3 import S3BackupStorage
from edt.application.auth import (
    AccountAlreadyExistsError,
    AccountNotFoundError,
    AuthError,
    AuthService,
    SystemClock,
)
from edt.application.backup import (
    BackupFailedError,
    BackupService,
    RestoreService,
    run_daemon,
)
from edt.application.establishments import (
    EstablishmentNameError,
    EstablishmentNotFoundError,
    EstablishmentService,
    UnknownAccountError,
)
from edt.application.teachers import (
    TeacherActiveError,
    TeacherNotFoundError,
    TeacherService,
    UnknownEstablishmentError,
)
from edt.config import BackupSettings, MissingSettingError, get_backup_settings, get_settings
from edt.domain.codes import Code
from edt.domain.ports import BackupRejectedError, StorageError
from edt.logging_config import configure_logging

MESSAGES = {
    Code.MOT_DE_PASSE_TROP_COURT: "Le mot de passe doit compter au moins {min_length} caractères.",
    Code.MOT_DE_PASSE_TROP_COURANT: "Ce mot de passe est trop courant. En choisir un autre.",
}


class CliError(Exception):
    pass


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        line = sys.stdin.readline()
        password = line.removesuffix("\n").removesuffix("\r")
    else:
        password = getpass.getpass("Mot de passe : ")
        confirmation = getpass.getpass("Confirmer le mot de passe : ")
        if password != confirmation:
            raise CliError("Les deux saisies du mot de passe diffèrent. Rien n'a été écrit.")
    if not password:
        raise CliError("Mot de passe vide. Rien n'a été écrit.")
    return password


def _create_account(args: argparse.Namespace) -> str:
    username = args.username.strip()
    if not username:
        raise CliError("L'identifiant ne peut pas être vide.")
    if len(username) > 200:
        raise CliError("L'identifiant ne peut pas dépasser 200 caractères.")

    settings = get_settings()
    engine = create_sqlite_engine(settings.database_path)
    try:
        try:
            upgrade_database(engine)
        except (MigrationBackupError, DatabaseNewerThanCodeError) as exc:
            raise CliError(str(exc)) from None
        session_factory = create_session_factory(engine)
        accounts = SqlAccountRepository(session_factory)
        service = AuthService(
            accounts=accounts,
            sessions=SqlSessionRepository(session_factory),
            hasher=Argon2idPasswordHasher(),
            clock=SystemClock(),
            session_ttl=timedelta(hours=settings.session_ttl_hours),
        )
        # Vérification anticipée, pour ne pas demander le mot de passe inutilement.
        if args.reset:
            if accounts.get_by_username(username) is None:
                raise CliError(f"Aucun compte « {username} ». Rien n'a été écrit.")
        elif accounts.get_by_username(username) is not None:
            raise CliError(
                f"Le compte « {username} » existe déjà. Pour changer son mot de passe : "
                f"edt create-account --reset --username {username}"
            )

        password = _read_password(args.password_stdin)
        try:
            if args.reset:
                service.reset_password(username, password)
                return f"Mot de passe du compte « {username} » remplacé ; toutes les sessions sont fermées."
            service.create_account(username, password)
            return f"Compte « {username} » créé."
        except AccountAlreadyExistsError:
            raise CliError(
                f"Le compte « {username} » existe déjà. Pour changer son mot de passe : "
                f"edt create-account --reset --username {username}"
            ) from None
        except AccountNotFoundError:
            raise CliError(f"Aucun compte « {username} ». Rien n'a été écrit.") from None
        except AuthError as exc:
            message = MESSAGES.get(exc.code, exc.code.value).format(**exc.params)
            raise CliError(f"Refusé ({exc.code.value}) : {message} Rien n'a été écrit.") from None
    finally:
        engine.dispose()


# --- Établissements ---------------------------------------------------------------------


@contextmanager
def _establishment_service() -> Iterator[EstablishmentService]:
    """Ouvre la base (migrée au besoin, comme ``create-account``) et le service."""
    engine = create_sqlite_engine(get_settings().database_path)
    try:
        try:
            upgrade_database(engine)
        except (MigrationBackupError, DatabaseNewerThanCodeError) as exc:
            raise CliError(str(exc)) from None
        session_factory = create_session_factory(engine)
        yield EstablishmentService(
            accounts=SqlAccountRepository(session_factory),
            establishments=SqlEstablishmentRepository(session_factory),
            clock=SystemClock(),
            logos=LogoImageConverter(),
            rooms=SqlRoomRepository(session_factory),
            course_types=SqlCourseTypeRepository(session_factory),
            teachers=SqlTeacherRepository(session_factory),
            holidays=SqlHolidayRepository(session_factory),
            absences=SqlAbsenceRepository(session_factory),
            countries=supported_countries(),
            regions=regions(),
        )
    finally:
        engine.dispose()


def _create_establishment(args: argparse.Namespace) -> str:
    with _establishment_service() as service:
        try:
            establishment = service.create(args.name)
        except EstablishmentNameError as exc:
            raise CliError(f"{exc} Rien n'a été écrit.") from None
    return f"Établissement « {establishment.name} » créé : identifiant {establishment.id}."


def _list_establishments(_args: argparse.Namespace) -> str:
    with _establishment_service() as service:
        rows = service.list_with_members()
    if not rows:
        return "Aucun établissement."
    lines = ["identifiant\tnom\tcomptes"]
    for row in rows:
        accounts = ", ".join(row.usernames) or "(aucun compte)"
        lines.append(f"{row.establishment.id}\t{row.establishment.name}\t{accounts}")
    return "\n".join(lines)


def _membership(args: argparse.Namespace, *, grant: bool) -> str:
    username = args.username.strip()
    if not username:
        raise CliError("L'identifiant ne peut pas être vide. Rien n'a été écrit.")
    try:
        establishment_id = int(args.establishment)
    except ValueError:
        raise CliError(
            f"Aucun établissement d'identifiant « {args.establishment} » "
            "(cf. edt list-establishments). Rien n'a été écrit."
        ) from None
    with _establishment_service() as service:
        try:
            if grant:
                establishment, changed = service.grant(username, establishment_id)
            else:
                establishment, changed = service.revoke(username, establishment_id)
        except UnknownAccountError:
            raise CliError(f"Aucun compte « {username} ». Rien n'a été écrit.") from None
        except EstablishmentNotFoundError:
            raise CliError(
                f"Aucun établissement d'identifiant « {establishment_id} » "
                "(cf. edt list-establishments). Rien n'a été écrit."
            ) from None
    target = f"« {establishment.name} » ({establishment.id})"
    if grant:
        if changed:
            return f"Compte « {username} » rattaché à l'établissement {target}."
        return f"Compte « {username} » déjà rattaché à l'établissement {target}."
    if changed:
        return f"Compte « {username} » retiré de l'établissement {target}."
    return f"Compte « {username} » n'était pas rattaché à l'établissement {target}."


def _grant(args: argparse.Namespace) -> str:
    return _membership(args, grant=True)


def _revoke(args: argparse.Namespace) -> str:
    return _membership(args, grant=False)


def _add_establishment_commands(commands: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    create = commands.add_parser(
        "create-establishment",
        allow_abbrev=False,
        help="créer un établissement et afficher son identifiant",
    )
    create.add_argument("name", metavar="nom", help="nom de l'établissement (80 caractères au plus)")
    create.set_defaults(handler=_create_establishment)
    commands.add_parser(
        "list-establishments",
        allow_abbrev=False,
        help="lister les établissements (identifiant, nom, comptes rattachés)",
    ).set_defaults(handler=_list_establishments)
    for name, handler, text in (
        ("grant", _grant, "rattacher un compte à un établissement"),
        ("revoke", _revoke, "retirer un compte d'un établissement"),
    ):
        parser = commands.add_parser(name, allow_abbrev=False, help=text)
        parser.add_argument("--username", required=True, help="identifiant de connexion")
        parser.add_argument(
            "--establishment", required=True, metavar="ID", help="identifiant de l'établissement"
        )
        parser.set_defaults(handler=handler)


# --- Professeurs (story 2.4) -------------------------------------------------------------


@contextmanager
def _teacher_service() -> Iterator[TeacherService]:
    """Ouvre la base (migrée au besoin) et le service des professeurs."""
    engine = create_sqlite_engine(get_settings().database_path)
    try:
        try:
            upgrade_database(engine)
        except (MigrationBackupError, DatabaseNewerThanCodeError) as exc:
            raise CliError(str(exc)) from None
        session_factory = create_session_factory(engine)
        yield TeacherService(
            teachers=SqlTeacherRepository(session_factory),
            clock=SystemClock(),
            establishments=SqlEstablishmentRepository(session_factory),
            absences=SqlAbsenceRepository(session_factory),
        )
    finally:
        engine.dispose()


def _identifier(value: str, what: str) -> int:
    try:
        return int(value.strip().removeprefix("#"))
    except ValueError:
        raise CliError(f"Identifiant {what} invalide : « {value} ». Rien n'a été écrit.") from None


def _unknown_establishment(establishment_id: int) -> CliError:
    return CliError(
        f"Aucun établissement d'identifiant « {establishment_id} » "
        "(cf. edt list-establishments). Rien n'a été écrit."
    )


def _teachers_list(args: argparse.Namespace) -> str:
    establishment_id = _identifier(args.establishment, "d'établissement")
    with _teacher_service() as service:
        try:
            teachers = service.list_for_operator(establishment_id)
        except UnknownEstablishmentError:
            raise _unknown_establishment(establishment_id) from None
    if not teachers:
        return "Aucun professeur."
    lines = ["identifiant\taffiché\tprénom NOM\tétat"]
    for named in teachers:
        teacher = named.teacher
        state = "archivé" if teacher.archived else "actif"
        lines.append(
            f"{teacher.id}\t{named.display_name}\t{teacher.first_name} {teacher.last_name}\t{state}"
        )
    return "\n".join(lines)


def _teachers_anonymize(args: argparse.Namespace) -> str:
    establishment_id = _identifier(args.establishment, "d'établissement")
    teacher_id = _identifier(args.teacher, "de professeur")
    with _teacher_service() as service:
        try:
            named = service.anonymize(establishment_id, teacher_id)
        except UnknownEstablishmentError:
            raise _unknown_establishment(establishment_id) from None
        except TeacherNotFoundError:
            raise CliError(
                f"Aucun professeur d'identifiant « {teacher_id} » dans l'établissement "
                f"{establishment_id} (cf. edt teachers list {establishment_id}). "
                "Rien n'a été écrit."
            ) from None
        except TeacherActiveError:
            raise CliError(
                f"Le professeur {teacher_id} est actif : l'archiver d'abord. Rien n'a été écrit."
            ) from None
    return (
        f"Professeur {teacher_id} anonymisé : affiché « {named.display_name} » ; "
        "niveaux et volume gardés."
    )


def _add_teacher_commands(commands: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    teachers = commands.add_parser(
        "teachers", allow_abbrev=False, help="professeurs d'un établissement (exploitation)"
    )
    actions = teachers.add_subparsers(dest="teachers_command", required=True)
    listing = actions.add_parser(
        "list", allow_abbrev=False, help="lister les professeurs, archivés compris"
    )
    listing.add_argument("establishment", metavar="établissement", help="identifiant")
    listing.set_defaults(handler=_teachers_list)
    anonymize = actions.add_parser(
        "anonymize",
        allow_abbrev=False,
        help="remplacer le nom d'un professeur archivé (niveaux et volume gardés)",
    )
    anonymize.add_argument("establishment", metavar="établissement", help="identifiant")
    anonymize.add_argument("teacher", metavar="professeur", help="identifiant (57 ou #57)")
    anonymize.set_defaults(handler=_teachers_anonymize)


# --- edt backup ------------------------------------------------------------------------


def _backup_settings(*, require_recipient: bool) -> BackupSettings:
    try:
        return get_backup_settings(require_recipient=require_recipient)
    except MissingSettingError as exc:
        raise CliError(f"Configuration de la sauvegarde incomplète : {exc}") from None


def _storage(settings: BackupSettings) -> S3BackupStorage:
    """Point d'injection (remplacé par un stockage en mémoire dans les tests)."""
    return S3BackupStorage(
        bucket=settings.bucket,
        region=settings.region,
        access_key_id=settings.access_key_id,
        secret_access_key=settings.secret_access_key,
        endpoint_url=settings.endpoint_url,
    )


def _backup_service(settings: BackupSettings) -> BackupService:
    assert settings.recipient is not None
    try:
        encryptor = AgeEncryptor(settings.recipient)
    except InvalidKeyError as exc:
        raise CliError(f"Configuration de la sauvegarde incomplète : {exc}.") from None
    return BackupService(
        storage=_storage(settings),
        encryptor=encryptor,
        database=SqliteBackupDatabase(get_settings().database_path),
        clock=SystemClock(),
        prefix=settings.prefix,
        retention_days=settings.retention_days,
    )


def _backup_run(_args: argparse.Namespace) -> str:
    service = _backup_service(_backup_settings(require_recipient=True))
    try:
        result = service.backup()
    except BackupFailedError as exc:
        # Pas de purge sans copie du jour (cf. BackupService.run_cycle).
        raise CliError(f"Sauvegarde échouée ({exc.code.value}) : {exc} Purge non faite.") from None
    service.purge_quietly()  # un échec est journalisé ; la sauvegarde reste réussie
    return f"Sauvegarde envoyée : {result.key} ({result.size} octets, sha256 {result.sha256})."


def _terminate(_signum: int, _frame: object) -> None:
    # PID 1 dans le conteneur : sans gestionnaire, SIGTERM serait ignoré.
    raise SystemExit(0)


def _backup_daemon(_args: argparse.Namespace) -> str:
    settings = _backup_settings(require_recipient=True)
    service = _backup_service(settings)
    signal.signal(signal.SIGTERM, _terminate)
    run_daemon(service, SystemClock(), settings.hour)
    return "Arrêt du service de sauvegarde."


def _restore_service(*, remote: bool) -> RestoreService:
    database = SqliteBackupDatabase(get_settings().database_path)
    if not remote:
        return RestoreService(database=database, clock=SystemClock())
    settings = _backup_settings(require_recipient=False)
    return RestoreService(
        database=database, clock=SystemClock(), storage=_storage(settings), prefix=settings.prefix
    )


def _backup_list(_args: argparse.Namespace) -> str:
    service = _restore_service(remote=True)
    try:
        backups = service.list()
    except StorageError as exc:
        raise CliError(f"Liste des sauvegardes impossible : {exc}") from None
    if not backups:
        return "Aucune sauvegarde."
    lines = [
        f"{b.key}\t{b.size} octets\t{b.created_at.isoformat().replace('+00:00', 'Z')}"
        for b in backups
    ]
    return "\n".join(lines)


def _backup_keygen(_args: argparse.Namespace) -> str:
    private, public = generate_keypair()
    return (
        "# Clé privée : à ranger HORS du serveur (gestionnaire de mots de passe).\n"
        "# Sans elle, aucune sauvegarde ne peut être restaurée.\n"
        f"{private}\n"
        "# Clé publique : à poser dans deploy/.env.\n"
        f"EDT_BACKUP_RECIPIENT={public}"
    )


def _read_identity(args: argparse.Namespace) -> AgeDecryptor:
    if args.identity_stdin:
        text = ""
        # Lecture ligne à ligne jusqu'à la clé : la suite de l'entrée reste disponible.
        for line in iter(sys.stdin.readline, ""):
            text += line
            if line.strip().startswith("AGE-SECRET-KEY-1"):
                break
    elif args.identity:
        try:
            with open(args.identity, encoding="utf-8") as handle:
                text = handle.read()
        except OSError as exc:
            raise CliError(f"Fichier de clé illisible : {exc.strerror}.") from None
    else:
        text = getpass.getpass("Clé privée age (AGE-SECRET-KEY-1…) : ")
    try:
        return AgeDecryptor(text)
    except InvalidKeyError as exc:
        raise CliError(f"Clé refusée : {exc}. Rien n'a été restauré.") from None


def _confirm(args: argparse.Namespace, source: str) -> None:
    if args.yes:
        return
    answer = input(
        f"Restaurer {source} ? La base actuelle sera mise de côté puis remplacée. "
        "Taper « oui » pour confirmer : "
    )
    if answer.strip().lower() != "oui":
        raise CliError("Restauration annulée. Rien n'a été modifié.")


def _backup_restore(args: argparse.Namespace) -> str:
    try:
        if args.local:
            service = _restore_service(remote=False)
            _confirm(args, args.local)
            result = service.restore_local(args.local)
        else:
            service = _restore_service(remote=True)
            decryptor = _read_identity(args)
            key = service.latest_key() if args.latest else args.object
            _confirm(args, key)
            result = service.restore_remote(key, decryptor)
    except (BackupRejectedError, DatabaseNewerThanCodeError) as exc:
        raise CliError(f"Restauration refusée : {exc} La base actuelle est intacte.") from None
    except StorageError as exc:
        raise CliError(f"Restauration impossible : {exc}. La base actuelle est intacte.") from None
    except OSError as exc:
        raise CliError(
            f"Restauration impossible : {exc}. La copie de la base actuelle éventuellement "
            "mise de côté est dans backups/ (pre-restore-…)."
        ) from None
    except EOFError:
        raise CliError("Restauration annulée (pas de confirmation). Rien n'a été modifié.") from None
    aside = f" ; ancienne base mise de côté : {result.set_aside}" if result.set_aside else ""
    return (
        f"Base restaurée depuis {result.source} "
        f"(révision {result.revision or 'aucune'}, sha256 {result.sha256}){aside}."
    )


def _add_backup_commands(commands: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    backup = commands.add_parser(
        "backup", allow_abbrev=False, help="sauvegarde chiffrée vers le stockage S3 (EDT_BACKUP_*)"
    )
    actions = backup.add_subparsers(dest="backup_command", required=True)
    actions.add_parser(
        "run", allow_abbrev=False, help="sauvegarder maintenant (puis purger les anciennes)"
    ).set_defaults(handler=_backup_run)
    actions.add_parser(
        "daemon", allow_abbrev=False, help="sauvegarder chaque jour à EDT_BACKUP_HOUR (UTC)"
    ).set_defaults(handler=_backup_daemon)
    actions.add_parser(
        "list", allow_abbrev=False, help="lister les sauvegardes distantes"
    ).set_defaults(handler=_backup_list)
    actions.add_parser(
        "keygen", allow_abbrev=False, help="afficher une nouvelle paire de clés age"
    ).set_defaults(handler=_backup_keygen)

    restore = actions.add_parser(
        "restore",
        allow_abbrev=False,
        help="restaurer une sauvegarde (à lancer par deploy/restore, serveur arrêté)",
    )
    source = restore.add_mutually_exclusive_group(required=True)
    source.add_argument("object", nargs="?", help="objet distant (cf. edt backup list)")
    source.add_argument("--latest", action="store_true", help="la sauvegarde distante la plus récente")
    source.add_argument("--local", metavar="FICHIER", help="copie locale du dossier backups/")
    key = restore.add_mutually_exclusive_group()
    key.add_argument("--identity", metavar="FICHIER", help="fichier de la clé privée age")
    key.add_argument(
        "--identity-stdin", action="store_true", help="lire la clé privée age sur l'entrée standard"
    )
    restore.add_argument("--yes", action="store_true", help="ne pas demander de confirmation")
    restore.set_defaults(handler=_backup_restore)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edt", description="Administration du serveur Emploi du temps.", allow_abbrev=False
    )
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser(
        "create-account",
        allow_abbrev=False,
        help="créer un compte, ou remplacer son mot de passe avec --reset",
    )
    create.add_argument("--username", required=True, help="identifiant de connexion")
    create.add_argument(
        "--reset",
        action="store_true",
        help="remplacer le mot de passe du compte existant et fermer toutes ses sessions",
    )
    create.add_argument(
        "--password-stdin",
        action="store_true",
        help="lire le mot de passe sur l'entrée standard (première ligne)",
    )
    create.set_defaults(handler=_create_account)
    _add_establishment_commands(commands)
    _add_teacher_commands(commands)
    _add_backup_commands(commands)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging()
    try:
        message = args.handler(args)
    except CliError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
