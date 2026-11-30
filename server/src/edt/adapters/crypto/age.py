"""Chiffrement au format age (``pyrage``) : seul module autorisé à importer ``pyrage``.

Paire de clés x25519 : le serveur ne connaît que la clé publique (``age1…``) ; la clé
privée (``AGE-SECRET-KEY-1…``) reste hors du serveur et n'est fournie qu'à la restauration.
"""

from __future__ import annotations

from pathlib import Path

import pyrage
from pyrage import x25519

from edt.domain.ports import DatabaseCopyError, DecryptionError


class InvalidKeyError(ValueError):
    """Clé age mal formée (le message ne contient jamais la clé)."""


def generate_keypair() -> tuple[str, str]:
    """Nouvelle paire : (clé privée, clé publique)."""
    identity = x25519.Identity.generate()
    return str(identity), str(identity.to_public())


def parse_identity(text: str) -> str:
    """Extrait la ligne ``AGE-SECRET-KEY-1…`` d'un fichier de clé age (commentaires ignorés)."""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("AGE-SECRET-KEY-1"):
            return line
    raise InvalidKeyError("aucune clé privée age (AGE-SECRET-KEY-1…) trouvée")


class AgeEncryptor:
    def __init__(self, recipient: str) -> None:
        try:
            self._recipient = x25519.Recipient.from_str(recipient.strip())
        except Exception as exc:  # pyrage.RecipientError, ValueError selon la version
            raise InvalidKeyError("clé publique age invalide (EDT_BACKUP_RECIPIENT)") from exc

    def encrypt(self, source: Path, destination: Path) -> None:
        try:
            pyrage.encrypt_file(str(source), str(destination), [self._recipient])
        except Exception as exc:
            destination.unlink(missing_ok=True)
            raise DatabaseCopyError(f"chiffrement impossible : {type(exc).__name__}") from exc


class AgeDecryptor:
    def __init__(self, identity: str) -> None:
        try:
            self._identity = x25519.Identity.from_str(parse_identity(identity))
        except InvalidKeyError:
            raise
        except Exception as exc:
            raise InvalidKeyError("clé privée age invalide") from exc

    def decrypt(self, source: Path, destination: Path) -> None:
        try:
            pyrage.decrypt_file(str(source), str(destination), [self._identity])
        except Exception as exc:
            # pyrage laisse un fichier partiel en cas d'échec.
            destination.unlink(missing_ok=True)
            raise DecryptionError(
                "Déchiffrement impossible : la clé fournie ne correspond pas à cette copie, "
                "ou la copie est altérée."
            ) from exc
