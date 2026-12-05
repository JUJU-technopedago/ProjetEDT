"""Cas d'usage des types de cours de l'établissement actif (story 2.3).

L'appartenance du compte à l'établissement est vérifiée avant (``require_establishment``) ;
chaque appel ne touche que les types de cours de ``establishment_id``. Règles et cohérence
volume/horaires viennent du domaine (:mod:`edt.domain.course_types`).
"""

from __future__ import annotations

from edt.domain.codes import Code
from edt.domain.course_types import (
    FIELD_NAME,
    Coherence,
    CourseTypeFields,
    coherence,
    course_type_name_key,
    draft_coherence,
    validate_course_type,
)
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.ports import (
    Clock,
    CourseType,
    CourseTypeNotFoundError,
    CourseTypeRepository,
    NameTakenError,
    RestoreConflictError,
)
from edt.domain.text import natural_key

__all__ = [
    "Coherence",
    "CourseTypeInput",
    "CourseTypeNotFoundError",
    "CourseTypeService",
    "EstablishmentRuleError",
]

# Saisie brute d'un type de cours : (nom, jours, début, fin, semaines, volume).
CourseTypeInput = tuple[str, object, object, object, object, object]


def _name_taken(name: str) -> EstablishmentRuleError:
    return EstablishmentRuleError(
        Code.NOM_TYPE_COURS_DEJA_UTILISE, {"field": FIELD_NAME, "name": name}
    )


def _impossible() -> EstablishmentRuleError:
    return EstablishmentRuleError(Code.ANNULATION_IMPOSSIBLE)


class CourseTypeService:
    def __init__(self, course_types: CourseTypeRepository, clock: Clock) -> None:
        self._course_types = course_types
        self._clock = clock

    def list(self, establishment_id: int) -> list[CourseType]:
        """Types de cours en ordre alphabétique naturel."""
        return sorted(
            self._course_types.list(establishment_id),
            key=lambda c: (natural_key(c.name), c.id),
        )

    def count(self, establishment_id: int) -> int:
        return self._course_types.count(establishment_id)

    @staticmethod
    def coherence_of(course_type: CourseType) -> Coherence:
        return coherence(course_type.fields())

    @staticmethod
    def draft_coherence(
        weekdays: object,
        start_minute: object,
        end_minute: object,
        session_weeks: object,
        planned_minutes: object,
    ) -> Coherence | None:
        """Cohérence d'une ligne en cours de saisie, sans rien enregistrer."""
        return draft_coherence(weekdays, start_minute, end_minute, session_weeks, planned_minutes)

    def create(self, establishment_id: int, data: CourseTypeInput) -> CourseType:
        fields = validate_course_type(*data)
        try:
            return self._course_types.add(
                establishment_id, fields, course_type_name_key(fields.name), self._clock.now()
            )
        except NameTakenError:
            raise _name_taken(fields.name) from None

    def replace(
        self, establishment_id: int, course_type_id: int, data: CourseTypeInput
    ) -> CourseType:
        """Lève :class:`CourseTypeNotFoundError` ou :class:`EstablishmentRuleError`."""
        fields = validate_course_type(*data)
        try:
            return self._course_types.replace(
                establishment_id,
                course_type_id,
                fields,
                course_type_name_key(fields.name),
                self._clock.now(),
            )
        except NameTakenError:
            raise _name_taken(fields.name) from None

    def delete(self, establishment_id: int, course_type_id: int) -> CourseType:
        return self._course_types.delete(establishment_id, course_type_id)

    def restore(
        self,
        establishment_id: int,
        course_type_id: int,
        expected: CourseTypeInput | None,
        previous: CourseTypeInput | None,
    ) -> None:
        """« Annuler » : si le type est exactement dans l'état ``expected`` (``None`` =
        absent), rétablit ``previous``. Refus : ``ANNULATION_IMPOSSIBLE``."""
        try:
            wanted: CourseTypeFields | None = (
                None if expected is None else validate_course_type(*expected)
            )
            restored: tuple[CourseTypeFields, str] | None = None
            if previous is not None:
                fields = validate_course_type(*previous)
                restored = (fields, course_type_name_key(fields.name))
        except EstablishmentRuleError:
            raise _impossible() from None
        try:
            self._course_types.restore(
                establishment_id, course_type_id, wanted, restored, self._clock.now()
            )
        except RestoreConflictError:
            raise _impossible() from None
