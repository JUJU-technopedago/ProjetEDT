"""Règles des salles (story 2.2) : nom seul, unique dans l'établissement.

L'unicité se juge sur la clé :func:`room_name_key` (casse et accents ignorés) : « salle 1 »
est refusé si « Salle 1 » existe.
"""

from __future__ import annotations

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.text import fold

ROOM_NAME_MAX_LENGTH = 40


def clean_room_name(name: str) -> str:
    """Nom sans espaces autour ; refusé s'il est vide ou dépasse 40 caractères."""
    cleaned = name.strip()
    if not cleaned or len(cleaned) > ROOM_NAME_MAX_LENGTH:
        raise EstablishmentRuleError(
            Code.NOM_SALLE_INVALIDE, {"max_length": ROOM_NAME_MAX_LENGTH}
        )
    return cleaned


def room_name_key(cleaned_name: str) -> str:
    """Clé d'unicité du nom (déjà nettoyé) dans l'établissement."""
    return fold(cleaned_name)
