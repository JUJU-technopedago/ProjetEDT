"""Cas d'usage des professeurs de l'établissement actif (story 2.4).

L'appartenance du compte à l'établissement est vérifiée avant (``require_establishment``),
sauf pour l'anonymisation, commande d'exploitation ; chaque appel ne touche que les
professeurs de ``establishment_id``. Les règles viennent du domaine
(:mod:`edt.domain.teachers`). Un professeur est archivé, jamais supprimé (AD-14) : seul
l'« Annuler » d'une création retire la ligne.
"""

from __future__ import annotations

from dataclasses import dataclass

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.ports import (
    AbsenceRepository,
    Clock,
    EstablishmentRepository,
    RestoreConflictError,
    Teacher,
    TeacherActiveError,
    TeacherNotFoundError,
    TeacherAbsence,
    TeacherRepository,
)
from edt.domain.teachers import (
    ANONYMOUS_FIRST_NAME,
    ANONYMOUS_LAST_NAME,
    TeacherState,
    display_names,
    sort_key,
    validate_teacher,
)
from edt.domain.unavailability import validate_unavailability

__all__ = [
    "EstablishmentRuleError",
    "NamedTeacher",
    "TeacherActiveError",
    "TeacherInput",
    "TeacherNotFoundError",
    "TeacherService",
    "TeacherStateInput",
    "UnknownEstablishmentError",
]

# Saisie brute d'un professeur : (prénom, NOM, niveaux autorisés, préférés, volume).
TeacherInput = tuple[object, object, object, object, object]
# État complet saisi pour « Annuler » : (saisie, archivé).
TeacherStateInput = tuple[TeacherInput, bool]


class UnknownEstablishmentError(Exception):
    """Aucun établissement ne porte cet identifiant (commande d'exploitation)."""


@dataclass(frozen=True, slots=True)
class NamedTeacher:
    """Professeur et sa forme affichée hors de la fiche (« Stéphane Z. », « … #4 »), avec le
    résumé de ses absences datées (story 2.7) : la prochaine (en cours ou à venir) et leur
    nombre total."""

    teacher: Teacher
    display_name: str
    next_absence: TeacherAbsence | None = None
    absence_count: int = 0


def _impossible() -> EstablishmentRuleError:
    return EstablishmentRuleError(Code.ANNULATION_IMPOSSIBLE)


def _state(data: TeacherStateInput) -> TeacherState:
    fields, archived = data
    return TeacherState(validate_teacher(*fields), archived)


class TeacherService:
    def __init__(
        self,
        teachers: TeacherRepository,
        clock: Clock,
        establishments: EstablishmentRepository,
        absences: AbsenceRepository,
    ) -> None:
        self._teachers = teachers
        self._clock = clock
        self._establishments = establishments
        self._absences = absences

    def _named(self, establishment_id: int) -> list[NamedTeacher]:
        """Tous les professeurs (archivés compris), triés, avec leur forme affichée et le
        résumé de leurs absences. Une absence est « prochaine » tant que son dernier jour
        n'est pas passé."""
        teachers = self._teachers.list(establishment_id)
        names = display_names((t.id, t.first_name, t.last_name) for t in teachers)
        teachers.sort(key=lambda t: sort_key(t.first_name, t.last_name, t.id))
        today = self._clock.now().date()
        counts: dict[int, int] = {}
        upcoming: dict[int, TeacherAbsence] = {}
        # Ordre chronologique : la première absence non passée est la prochaine.
        for item in self._absences.list_for_establishment(establishment_id):
            counts[item.teacher_id] = counts.get(item.teacher_id, 0) + 1
            if item.absence.end_date >= today:
                upcoming.setdefault(item.teacher_id, item)
        return [
            NamedTeacher(t, names[t.id], upcoming.get(t.id), counts.get(t.id, 0))
            for t in teachers
        ]

    def _one(self, establishment_id: int, teacher: Teacher) -> NamedTeacher:
        """Professeur relu avec sa forme affichée ; lève :class:`TeacherNotFoundError` s'il a
        disparu entre l'écriture et la relecture."""
        named = next((n for n in self._named(establishment_id) if n.teacher.id == teacher.id), None)
        if named is None:
            raise TeacherNotFoundError(teacher.id)
        return named

    def list(self, establishment_id: int, *, include_archived: bool = False) -> list[NamedTeacher]:
        """Professeurs en ordre alphabétique naturel (NOM, prénom) ; actifs seulement par
        défaut. La forme affichée tient compte des archivés."""
        return [
            named
            for named in self._named(establishment_id)
            if include_archived or not named.teacher.archived
        ]

    def count_active(self, establishment_id: int) -> int:
        return self._teachers.count_active(establishment_id)

    def create(self, establishment_id: int, data: TeacherInput) -> NamedTeacher:
        fields = validate_teacher(*data)
        teacher = self._teachers.add(establishment_id, fields, self._clock.now())
        return self._one(establishment_id, teacher)

    def replace(self, establishment_id: int, teacher_id: int, data: TeacherInput) -> NamedTeacher:
        """Lève :class:`TeacherNotFoundError` ou :class:`EstablishmentRuleError`."""
        fields = validate_teacher(*data)
        teacher = self._teachers.replace(establishment_id, teacher_id, fields, self._clock.now())
        return self._one(establishment_id, teacher)

    def replace_unavailability(
        self, establishment_id: int, teacher_id: int, slots: object
    ) -> NamedTeacher:
        """Remplace toutes les indisponibilités récurrentes d'un professeur actif par
        ``slots`` (``(jour, début, fin)``), validées, fusionnées et triées par le domaine.
        Lève :class:`EstablishmentRuleError` ou :class:`TeacherNotFoundError` (professeur
        inconnu, d'un autre établissement ou archivé). Les plages suivent le pas de saisie
        de l'établissement (story 2.9)."""
        establishment = self._establishments.get(establishment_id)
        if establishment is None:
            raise TeacherNotFoundError(teacher_id)
        merged = validate_unavailability(slots, establishment.time_step_minutes)
        teacher = self._teachers.replace_unavailability(
            establishment_id, teacher_id, merged, self._clock.now()
        )
        return self._one(establishment_id, teacher)

    def set_archived(self, establishment_id: int, teacher_id: int, archived: bool) -> NamedTeacher:
        """Archive (ou réactive) ; sans effet s'il l'est déjà. Lève
        :class:`TeacherNotFoundError`."""
        teacher = self._teachers.set_archived(
            establishment_id, teacher_id, archived, self._clock.now()
        )
        return self._one(establishment_id, teacher)

    def restore(
        self,
        establishment_id: int,
        teacher_id: int,
        expected: TeacherStateInput,
        previous: TeacherStateInput | None,
    ) -> None:
        """« Annuler » : si le professeur est exactement dans l'état ``expected``, rétablit
        ``previous`` (``None`` : retire un professeur tout juste créé). Refus :
        ``ANNULATION_IMPOSSIBLE``."""
        try:
            wanted = _state(expected)
            restored = None if previous is None else _state(previous)
        except EstablishmentRuleError:
            raise _impossible() from None
        try:
            self._teachers.restore(
                establishment_id, teacher_id, wanted, restored, self._clock.now()
            )
        except RestoreConflictError:
            raise _impossible() from None

    # --- Exploitation (CLI) -----------------------------------------------

    def _require_establishment(self, establishment_id: int) -> None:
        if self._establishments.get(establishment_id) is None:
            raise UnknownEstablishmentError(establishment_id)

    def list_for_operator(self, establishment_id: int) -> list[NamedTeacher]:
        """Tous les professeurs, archivés compris ; lève :class:`UnknownEstablishmentError`."""
        self._require_establishment(establishment_id)
        return self.list(establishment_id, include_archived=True)

    def anonymize(self, establishment_id: int, teacher_id: int) -> NamedTeacher:
        """Remplace le nom d'un professeur archivé par « Professeur Anonymisé » et supprime
        toutes ses absences datées, dans la même transaction (RGPD) ; niveaux et volume sont
        gardés, les mois déjà générés ne sont pas touchés. Lève :class:`UnknownEstablishmentError`,
        :class:`TeacherNotFoundError` ou :class:`TeacherActiveError`."""
        self._require_establishment(establishment_id)
        teacher = self._teachers.anonymize(
            establishment_id,
            teacher_id,
            ANONYMOUS_FIRST_NAME,
            ANONYMOUS_LAST_NAME,
            self._clock.now(),
        )
        return self._one(establishment_id, teacher)
