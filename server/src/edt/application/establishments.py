"""Cas d'usage des établissements : création, rattachement des comptes, appartenance."""

from __future__ import annotations

import unicodedata

from edt.domain.ports import (
    AccountRepository,
    Clock,
    Establishment,
    EstablishmentMembers,
    EstablishmentRepository,
)

NAME_MAX_LENGTH = 80


class EstablishmentNameError(Exception):
    """Nom d'établissement vide ou trop long."""


class EstablishmentNotFoundError(Exception):
    """Établissement inexistant, ou auquel le compte n'est pas rattaché (même refus)."""


class UnknownAccountError(Exception):
    """Aucun compte ne porte cet identifiant."""


def _sort_key(name: str) -> str:
    """Clé de tri insensible à la casse et aux accents (« École » avec les « E »)."""
    decomposed = unicodedata.normalize("NFKD", name)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


class EstablishmentService:
    def __init__(
        self,
        accounts: AccountRepository,
        establishments: EstablishmentRepository,
        clock: Clock,
    ) -> None:
        self._accounts = accounts
        self._establishments = establishments
        self._clock = clock

    # --- Exploitation (CLI) -----------------------------------------------

    def create(self, name: str) -> Establishment:
        name = name.strip()
        if not name:
            raise EstablishmentNameError("Le nom de l'établissement ne peut pas être vide.")
        if len(name) > NAME_MAX_LENGTH:
            raise EstablishmentNameError(
                f"Le nom de l'établissement ne peut pas dépasser {NAME_MAX_LENGTH} caractères."
            )
        return self._establishments.add(name, self._clock.now())

    def list_with_members(self) -> list[EstablishmentMembers]:
        return self._establishments.list_with_members()

    def _resolve(self, username: str, establishment_id: int) -> tuple[int, Establishment]:
        account = self._accounts.get_by_username(username)
        if account is None:
            raise UnknownAccountError(username)
        establishment = self._establishments.get(establishment_id)
        if establishment is None:
            raise EstablishmentNotFoundError(establishment_id)
        return account.id, establishment

    def grant(self, username: str, establishment_id: int) -> tuple[Establishment, bool]:
        """Rattache le compte ; renvoie l'établissement et ``False`` s'il l'était déjà."""
        account_id, establishment = self._resolve(username, establishment_id)
        return establishment, self._establishments.grant(account_id, establishment.id)

    def revoke(self, username: str, establishment_id: int) -> tuple[Establishment, bool]:
        """Retire le rattachement ; renvoie l'établissement et ``False`` s'il n'existait pas."""
        account_id, establishment = self._resolve(username, establishment_id)
        return establishment, self._establishments.revoke(account_id, establishment.id)

    # --- Compte connecté (API) --------------------------------------------

    def list_for_account(self, account_id: int) -> list[Establishment]:
        """Établissements du compte, triés par nom (casse et accents ignorés) puis identifiant."""
        return sorted(
            self._establishments.list_for_account(account_id),
            key=lambda e: (_sort_key(e.name), e.id),
        )

    def get_for_account(self, account_id: int, establishment_id: int) -> Establishment:
        establishment = self._establishments.get_for_account(account_id, establishment_id)
        if establishment is None:
            raise EstablishmentNotFoundError(establishment_id)
        return establishment
