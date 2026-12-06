"""Règles des professeurs (story 2.4) : prénom, NOM, niveaux autorisés et préférés,
volume habituel par mois ; forme courte du nom affichée hors de la fiche.

Niveaux CECRL ``A1`` à ``C2``, stockés dans cet ordre, sans doublon ; un niveau préféré est
toujours autorisé. Volume en minutes entières (AD-10), de 1 h à 200 h. Chaque refus porte
``params["field"]`` : le champ visé, pour afficher l'erreur sous la bonne cellule.

Un professeur n'est jamais supprimé (AD-14) : il est archivé, puis éventuellement
anonymisé par l'exploitant. Les homonymes sont permis : la forme courte (« Stéphane Z. »)
est suivie de l'identifiant (« Stéphane Z. #4 ») quand deux professeurs la partagent.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.text import fold, natural_key

LEVELS: tuple[str, ...] = ("A1", "A2", "B1", "B2", "C1", "C2")
TEACHER_NAME_MAX_LENGTH = 40
MINUTES_PER_HOUR = 60
PLANNED_MINUTES_MIN = 1 * MINUTES_PER_HOUR
PLANNED_MINUTES_MAX = 200 * MINUTES_PER_HOUR

# Nom donné par l'anonymisation (forme courte « Professeur A. »).
ANONYMOUS_FIRST_NAME = "Professeur"
ANONYMOUS_LAST_NAME = "Anonymisé"

FIELD_FIRST_NAME = "first_name"
FIELD_LAST_NAME = "last_name"
FIELD_ALLOWED = "allowed_levels"
FIELD_PREFERRED = "preferred_levels"
FIELD_PLANNED = "planned_minutes"


@dataclass(frozen=True, slots=True)
class TeacherFields:
    """Champs saisis d'un professeur, validés (sans identifiant ni archivage)."""

    first_name: str
    last_name: str
    allowed_levels: tuple[str, ...]
    preferred_levels: tuple[str, ...]
    planned_minutes: int


@dataclass(frozen=True, slots=True)
class TeacherState:
    """État complet d'un professeur, comparé et rétabli par « Annuler »."""

    fields: TeacherFields
    archived: bool


def _refuse(code: Code, field: str, **params: Any) -> EstablishmentRuleError:
    return EstablishmentRuleError(code, {"field": field, **params})


def _clean_name(value: object, code: Code, field: str) -> str:
    """Nom sans espaces autour ni espaces répétés ; 1 à 40 caractères."""
    cleaned = " ".join(value.split()) if isinstance(value, str) else ""
    if not cleaned or len(cleaned) > TEACHER_NAME_MAX_LENGTH:
        raise _refuse(code, field, max_length=TEACHER_NAME_MAX_LENGTH)
    return cleaned


def _levels(value: object, field: str) -> tuple[str, ...]:
    """Niveaux connus, dans l'ordre CECRL, sans doublon ; ``None`` = aucun."""
    if value is None:
        return ()
    if not isinstance(value, list | tuple) or any(level not in LEVELS for level in value):
        raise _refuse(Code.NIVEAU_INVALIDE, field)
    return tuple(level for level in LEVELS if level in value)


def _planned(value: object) -> int:
    """Minutes entières (``1920.0`` accepté) entre 1 h et 200 h ; ``bool`` refusé."""
    minutes: int | None = None
    if isinstance(value, int) and not isinstance(value, bool):
        minutes = value
    elif isinstance(value, float) and value.is_integer():
        minutes = int(value)
    if minutes is None or not PLANNED_MINUTES_MIN <= minutes <= PLANNED_MINUTES_MAX:
        raise _refuse(
            Code.VOLUME_PROFESSEUR_INVALIDE,
            FIELD_PLANNED,
            min_minutes=PLANNED_MINUTES_MIN,
            max_minutes=PLANNED_MINUTES_MAX,
        )
    return minutes


def validate_teacher(
    first_name: object,
    last_name: object,
    allowed_levels: object,
    preferred_levels: object,
    planned_minutes: object,
) -> TeacherFields:
    """Professeur saisi, validé dans l'ordre des colonnes ; lève
    :class:`EstablishmentRuleError` (avec ``params["field"]``)."""
    first = _clean_name(first_name, Code.PRENOM_PROFESSEUR_INVALIDE, FIELD_FIRST_NAME)
    last = _clean_name(last_name, Code.NOM_PROFESSEUR_INVALIDE, FIELD_LAST_NAME)
    allowed = _levels(allowed_levels, FIELD_ALLOWED)
    if not allowed:
        raise _refuse(Code.NIVEAUX_PROFESSEUR_VIDES, FIELD_ALLOWED)
    preferred = _levels(preferred_levels, FIELD_PREFERRED)
    if not set(preferred) <= set(allowed):
        raise _refuse(Code.NIVEAU_PREFERE_NON_AUTORISE, FIELD_PREFERRED)
    return TeacherFields(
        first_name=first,
        last_name=last,
        allowed_levels=allowed,
        preferred_levels=preferred,
        planned_minutes=_planned(planned_minutes),
    )


def short_name(first_name: str, last_name: str) -> str:
    """Prénom et initiale du NOM : « Stéphane Z. » pour Stéphane Zweig."""
    return f"{first_name} {last_name[:1].upper()}."


def display_names(teachers: Iterable[tuple[int, str, str]]) -> dict[int, str]:
    """Forme affichée de chaque professeur ``(id, prénom, NOM)`` de l'établissement,
    archivés compris : la forme courte, suivie de ``#id`` si un autre professeur la partage
    (casse et accents ignorés)."""
    named = [(teacher_id, short_name(first, last)) for teacher_id, first, last in teachers]
    shared = Counter(fold(name) for _, name in named)
    return {
        teacher_id: f"{name} #{teacher_id}" if shared[fold(name)] > 1 else name
        for teacher_id, name in named
    }


def sort_key(first_name: str, last_name: str, teacher_id: int) -> tuple[Any, ...]:
    """Ordre alphabétique naturel par NOM, puis prénom, puis identifiant."""
    return (natural_key(last_name), natural_key(first_name), teacher_id)
