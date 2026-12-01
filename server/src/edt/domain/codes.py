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

    # Authentification (story 1.2)
    IDENTIFIANTS_INCORRECTS = "IDENTIFIANTS_INCORRECTS"
    NON_AUTHENTIFIE = "NON_AUTHENTIFIE"
    SESSION_EXPIREE = "SESSION_EXPIREE"
    TROP_DE_TENTATIVES = "TROP_DE_TENTATIVES"
    ORIGINE_REFUSEE = "ORIGINE_REFUSEE"
    MOT_DE_PASSE_TROP_COURT = "MOT_DE_PASSE_TROP_COURT"
    MOT_DE_PASSE_TROP_COURANT = "MOT_DE_PASSE_TROP_COURANT"

    # Établissements (story 1.6) : inexistant ou non rattaché, même réponse.
    ETABLISSEMENT_INTROUVABLE = "ETABLISSEMENT_INTROUVABLE"

    # Sauvegarde distante (story 1.5) : journalisés par le service ``backup``.
    SAUVEGARDE_ENVOI_ECHOUE = "SAUVEGARDE_ENVOI_ECHOUE"
    SAUVEGARDE_COPIE_ECHOUEE = "SAUVEGARDE_COPIE_ECHOUEE"
    SAUVEGARDE_PURGE_ECHOUEE = "SAUVEGARDE_PURGE_ECHOUEE"
