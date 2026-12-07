"""Cas d'usage des absences datées d'un professeur (story 2.7).

L'appartenance du compte à l'établissement est vérifiée avant (``require_establishment``) ;
chaque appel ne touche que les absences d'un professeur de ``establishment_id`` (sinon
:class:`TeacherNotFoundError`), archivé compris : ses absences restent consultables et
modifiables pour préparer un retour. Les règles viennent du domaine
(:mod:`edt.domain.absence`) : heures sur le pas de saisie de l'établissement (story 2.9),
fin qui suit strictement le début, jamais deux absences qui se recouvrent (contrôlé par le
dépôt sous le verrou d'écriture : deux envois simultanés ne passent pas tous les deux).
"""

from __future__ import annotations

from typing import Any

from edt.domain.absence import Absence, validate_absence
from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.ports import (
    AbsenceNotFoundError,
    AbsenceOverlapError,
    AbsenceRepository,
    EstablishmentRepository,
    RestoreConflictError,
    TeacherAbsence,
    TeacherNotFoundError,
)

__all__ = [
    "AbsenceConflictError",
    "AbsenceInput",
    "AbsenceNotFoundError",
    "AbsenceService",
    "EstablishmentRuleError",
    "TeacherNotFoundError",
]

# Saisie brute d'une absence : (start_date, start_minute, end_date, end_minute).
AbsenceInput = tuple[object, object, object, object]


class AbsenceConflictError(Exception):
    """Refus lié à l'état des autres absences (``409``) : ``ABSENCE_CHEVAUCHEMENT``
    (``params`` décrit l'absence existante) ou ``ANNULATION_IMPOSSIBLE``."""

    def __init__(self, code: Code, params: dict[str, Any] | None = None) -> None:
        super().__init__(code.value)
        self.code = code
        self.params = params or {}


def _overlap(existing: TeacherAbsence) -> AbsenceConflictError:
    absence = existing.absence
    return AbsenceConflictError(
        Code.ABSENCE_CHEVAUCHEMENT,
        {
            "absence_id": existing.id,
            "start_date": absence.start_date.isoformat(),
            "start_minute": absence.start_minute,
            "end_date": absence.end_date.isoformat(),
            "end_minute": absence.end_minute,
        },
    )


class AbsenceService:
    def __init__(self, absences: AbsenceRepository, establishments: EstablishmentRepository) -> None:
        self._absences = absences
        self._establishments = establishments

    def _step(self, establishment_id: int, teacher_id: int) -> int:
        establishment = self._establishments.get(establishment_id)
        if establishment is None:
            raise TeacherNotFoundError(teacher_id)
        return establishment.time_step_minutes

    def _validate(self, establishment_id: int, teacher_id: int, data: AbsenceInput) -> Absence:
        return validate_absence(data, self._step(establishment_id, teacher_id))

    def list(self, establishment_id: int, teacher_id: int) -> list[TeacherAbsence]:
        """Absences du professeur dans l'ordre chronologique ; lève
        :class:`TeacherNotFoundError`."""
        return self._absences.list(establishment_id, teacher_id)

    def create(self, establishment_id: int, teacher_id: int, data: AbsenceInput) -> TeacherAbsence:
        """Lève :class:`EstablishmentRuleError` (``ABSENCE_INVALIDE``),
        :class:`AbsenceConflictError` ou :class:`TeacherNotFoundError`."""
        absence = self._validate(establishment_id, teacher_id, data)
        try:
            return self._absences.create(establishment_id, teacher_id, absence)
        except AbsenceOverlapError as exc:
            raise _overlap(exc.existing) from None

    def update(
        self, establishment_id: int, teacher_id: int, absence_id: int, data: AbsenceInput
    ) -> TeacherAbsence:
        """Remplace les dates et heures ; lève aussi :class:`AbsenceNotFoundError`."""
        absence = self._validate(establishment_id, teacher_id, data)
        try:
            return self._absences.update(establishment_id, teacher_id, absence_id, absence)
        except AbsenceOverlapError as exc:
            raise _overlap(exc.existing) from None

    def delete(self, establishment_id: int, teacher_id: int, absence_id: int) -> TeacherAbsence:
        """Renvoie l'absence supprimée (pour « Annuler ») ; lève
        :class:`TeacherNotFoundError` ou :class:`AbsenceNotFoundError`."""
        return self._absences.delete(establishment_id, teacher_id, absence_id)

    def restore(
        self, establishment_id: int, teacher_id: int, absence_id: int, data: AbsenceInput
    ) -> None:
        """« Annuler » une suppression : recrée l'absence exacte avec le même id. Refus
        (absence revenue, place prise, saisie devenue invalide) : ``ANNULATION_IMPOSSIBLE``."""
        step = self._step(establishment_id, teacher_id)
        try:
            absence = validate_absence(data, step)
        except EstablishmentRuleError:
            raise AbsenceConflictError(Code.ANNULATION_IMPOSSIBLE) from None
        try:
            self._absences.restore(establishment_id, teacher_id, absence_id, absence)
        except RestoreConflictError:
            raise AbsenceConflictError(Code.ANNULATION_IMPOSSIBLE) from None
