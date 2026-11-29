"""Règle de mot de passe : longueur minimale et refus des mots de passe courants."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from edt.domain.codes import Code

MIN_LENGTH = 12
COMMON_PASSWORDS_FILE = Path(__file__).with_name("common_passwords.txt")


@lru_cache(maxsize=1)
def common_passwords() -> frozenset[str]:
    """Liste des mots de passe courants, en minuscules (voir l'en-tête du fichier)."""
    lines = COMMON_PASSWORDS_FILE.read_text(encoding="utf-8").splitlines()
    return frozenset(
        line.strip().casefold()
        for line in lines
        if line.strip() and not line.startswith("#")
    )


def password_problem(password: str) -> tuple[Code, dict[str, int]] | None:
    """Renvoie ``(code, params)`` si le mot de passe est refusé, ``None`` sinon."""
    if len(password) < MIN_LENGTH:
        return Code.MOT_DE_PASSE_TROP_COURT, {"min_length": MIN_LENGTH}
    if password.casefold() in common_passwords():
        return Code.MOT_DE_PASSE_TROP_COURANT, {}
    return None
