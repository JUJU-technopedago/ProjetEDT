"""Registre des codes renvoyés par le serveur.

Source unique : chaque code est déclaré ici une seule fois, en MAJUSCULES_SNAKE,
et doit avoir sa clé ``codes.<CODE>`` dans ``i18n/fr.json`` (vérifié en CI).
"""

from __future__ import annotations

from enum import StrEnum


class Code(StrEnum):
    """Codes d'erreur et de message connus du serveur."""

    REQUETE_INVALIDE = "REQUETE_INVALIDE"
    RESSOURCE_INTROUVABLE = "RESSOURCE_INTROUVABLE"
    ERREUR_INTERNE = "ERREUR_INTERNE"
