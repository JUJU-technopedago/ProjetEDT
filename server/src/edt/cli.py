"""Ligne de commande ``edt``.

``edt create-account --username NOM [--reset] [--password-stdin]``

Le mot de passe est saisi deux fois sans écho (``getpass``) ou lu sur l'entrée
standard (``--password-stdin``) ; il n'est jamais accepté en argument ni journalisé.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from collections.abc import Sequence
from datetime import timedelta

from edt.adapters.db.backup import MigrationBackupError
from edt.adapters.db.engine import (
    DatabaseNewerThanCodeError,
    create_session_factory,
    create_sqlite_engine,
    upgrade_database,
)
from edt.adapters.db.repositories import SqlAccountRepository, SqlSessionRepository
from edt.adapters.security.argon2 import Argon2idPasswordHasher
from edt.application.auth import (
    AccountAlreadyExistsError,
    AccountNotFoundError,
    AuthError,
    AuthService,
    SystemClock,
)
from edt.config import get_settings
from edt.domain.codes import Code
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
        elif accounts.count() > 0:
            raise CliError(
                "Un compte existe déjà. Pour changer son mot de passe : "
                "edt create-account --reset --username <identifiant>"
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
                "Un compte existe déjà. Pour changer son mot de passe : "
                "edt create-account --reset --username <identifiant>"
            ) from None
        except AccountNotFoundError:
            raise CliError(f"Aucun compte « {username} ». Rien n'a été écrit.") from None
        except AuthError as exc:
            message = MESSAGES.get(exc.code, exc.code.value).format(**exc.params)
            raise CliError(f"Refusé ({exc.code.value}) : {message} Rien n'a été écrit.") from None
    finally:
        engine.dispose()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edt", description="Administration du serveur Emploi du temps.", allow_abbrev=False
    )
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser(
        "create-account",
        allow_abbrev=False,
        help="créer le compte unique, ou remplacer son mot de passe avec --reset",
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
