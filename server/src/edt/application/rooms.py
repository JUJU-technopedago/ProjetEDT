"""Cas d'usage des salles de l'établissement actif (story 2.2).

L'appartenance du compte à l'établissement est vérifiée avant (``require_establishment``) ;
chaque appel ne touche que les salles de ``establishment_id``.
"""

from __future__ import annotations

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.ports import (
    Clock,
    NameTakenError,
    RestoreConflictError,
    Room,
    RoomNotFoundError,
    RoomRepository,
)
from edt.domain.rooms import clean_room_name, room_name_key
from edt.domain.text import natural_key

__all__ = ["EstablishmentRuleError", "RoomNotFoundError", "RoomService"]


def _name_taken(name: str) -> EstablishmentRuleError:
    return EstablishmentRuleError(Code.NOM_SALLE_DEJA_UTILISE, {"name": name})


class RoomService:
    def __init__(self, rooms: RoomRepository, clock: Clock) -> None:
        self._rooms = rooms
        self._clock = clock

    def list(self, establishment_id: int) -> list[Room]:
        """Salles en ordre alphabétique naturel (« Salle 2 » avant « Salle 10 »)."""
        return sorted(
            self._rooms.list(establishment_id), key=lambda r: (natural_key(r.name), r.id)
        )

    def count(self, establishment_id: int) -> int:
        return self._rooms.count(establishment_id)

    def create(self, establishment_id: int, name: str) -> Room:
        cleaned = clean_room_name(name)
        try:
            return self._rooms.add(
                establishment_id, cleaned, room_name_key(cleaned), self._clock.now()
            )
        except NameTakenError:
            raise _name_taken(cleaned) from None

    def rename(self, establishment_id: int, room_id: int, name: str) -> Room:
        """Lève :class:`RoomNotFoundError` ou :class:`EstablishmentRuleError`."""
        cleaned = clean_room_name(name)
        try:
            return self._rooms.rename(
                establishment_id, room_id, cleaned, room_name_key(cleaned), self._clock.now()
            )
        except NameTakenError:
            raise _name_taken(cleaned) from None

    def delete(self, establishment_id: int, room_id: int) -> Room:
        return self._rooms.delete(establishment_id, room_id)

    def restore(
        self,
        establishment_id: int,
        room_id: int,
        expected: str | None,
        previous: str | None,
    ) -> None:
        """« Annuler » : si la salle est dans l'état ``expected`` (nom, ou ``None`` =
        absente), rétablit ``previous``. Refus : ``ANNULATION_IMPOSSIBLE``."""
        restored: tuple[str, str] | None = None
        if previous is not None:
            try:
                cleaned = clean_room_name(previous)
            except EstablishmentRuleError:
                raise EstablishmentRuleError(Code.ANNULATION_IMPOSSIBLE) from None
            restored = (cleaned, room_name_key(cleaned))
        try:
            self._rooms.restore(
                establishment_id, room_id, expected, restored, self._clock.now()
            )
        except RestoreConflictError:
            raise EstablishmentRuleError(Code.ANNULATION_IMPOSSIBLE) from None
