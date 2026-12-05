"""Comparaison et tri des noms saisis (établissements, salles…)."""

from __future__ import annotations

import re
import unicodedata

_DIGITS = re.compile(r"(\d+)")


def fold(text: str) -> str:
    """Forme comparable : casse et accents ignorés (« École » = « ecole »)."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def natural_key(text: str) -> tuple[tuple[int, int | str], ...]:
    """Clé de tri naturel sur :func:`fold` : « Salle 2 » avant « Salle 10 »."""
    return tuple(
        (0, int(part)) if part.isdecimal() else (1, part)
        for part in _DIGITS.split(fold(text))
        if part
    )
