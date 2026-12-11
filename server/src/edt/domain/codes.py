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

    # Réglages de l'établissement (story 2.1).
    NOM_ETABLISSEMENT_INVALIDE = "NOM_ETABLISSEMENT_INVALIDE"
    PAYS_NON_SUPPORTE = "PAYS_NON_SUPPORTE"
    ZONE_INVALIDE = "ZONE_INVALIDE"
    SEUIL_HORS_BORNES = "SEUIL_HORS_BORNES"
    LOGO_TROP_LOURD = "LOGO_TROP_LOURD"
    LOGO_FORMAT_REFUSE = "LOGO_FORMAT_REFUSE"
    # Résumés des onglets de la page Établissement.
    ONGLET_A_FAIRE = "ONGLET_A_FAIRE"
    ONGLET_REGLAGES_FAIT = "ONGLET_REGLAGES_FAIT"

    # Story 2.2 : salles de l'établissement.
    NOM_SALLE_INVALIDE = "NOM_SALLE_INVALIDE"
    NOM_SALLE_DEJA_UTILISE = "NOM_SALLE_DEJA_UTILISE"
    # « Annuler » refusé : l'état a changé entre-temps (générique, réutilisé par 2.3–2.5).
    ANNULATION_IMPOSSIBLE = "ANNULATION_IMPOSSIBLE"
    ONGLET_SALLES_FAIT = "ONGLET_SALLES_FAIT"

    # Story 2.3 : types de cours de l'établissement (refus avec ``params.field``).
    NOM_TYPE_COURS_INVALIDE = "NOM_TYPE_COURS_INVALIDE"
    NOM_TYPE_COURS_DEJA_UTILISE = "NOM_TYPE_COURS_DEJA_UTILISE"
    JOURS_COURS_VIDE = "JOURS_COURS_VIDE"
    JOURS_COURS_INVALIDE = "JOURS_COURS_INVALIDE"
    HORAIRE_COURS_INVALIDE = "HORAIRE_COURS_INVALIDE"
    DUREE_SESSION_INVALIDE = "DUREE_SESSION_INVALIDE"
    VOLUME_COURS_INVALIDE = "VOLUME_COURS_INVALIDE"
    # Cohérence volume/horaires : jamais un refus.
    COHERENCE_OK = "COHERENCE_OK"
    VOLUME_INCOHERENT = "VOLUME_INCOHERENT"
    ONGLET_TYPES_COURS_FAIT = "ONGLET_TYPES_COURS_FAIT"

    # Story 2.4 : professeurs de l'établissement (refus avec ``params.field``).
    PRENOM_PROFESSEUR_INVALIDE = "PRENOM_PROFESSEUR_INVALIDE"
    NOM_PROFESSEUR_INVALIDE = "NOM_PROFESSEUR_INVALIDE"
    NIVEAU_INVALIDE = "NIVEAU_INVALIDE"
    NIVEAUX_PROFESSEUR_VIDES = "NIVEAUX_PROFESSEUR_VIDES"
    NIVEAU_PREFERE_NON_AUTORISE = "NIVEAU_PREFERE_NON_AUTORISE"
    VOLUME_PROFESSEUR_INVALIDE = "VOLUME_PROFESSEUR_INVALIDE"
    ONGLET_PROFESSEURS_FAIT = "ONGLET_PROFESSEURS_FAIT"

    # Story 2.5 : indisponibilités récurrentes (``params.field`` et ``params.index``).
    INDISPONIBILITE_INVALIDE = "INDISPONIBILITE_INVALIDE"

    # Story 2.6 : jours fériés (refus avec ``params.field``).
    PAYS_NON_REGLE = "PAYS_NON_REGLE"
    ANNEE_INVALIDE = "ANNEE_INVALIDE"
    NOM_FERIE_INVALIDE = "NOM_FERIE_INVALIDE"
    PERIODE_FERIE_INVALIDE = "PERIODE_FERIE_INVALIDE"
    DATE_FERIE_INVALIDE = "DATE_FERIE_INVALIDE"
    DATE_FERIE_OCCUPEE = "DATE_FERIE_OCCUPEE"
    ONGLET_JOURS_FERIES_FAIT = "ONGLET_JOURS_FERIES_FAIT"
    # Story 2.10 : résumé avec les jours travaillés exceptionnels ``{count, workdays, year}``.
    ONGLET_JOURS_FERIES_ET_TRAVAILLES_FAIT = "ONGLET_JOURS_FERIES_ET_TRAVAILLES_FAIT"

    # Story 2.9 : pas de saisie des horaires (30 min ou 1 h).
    PAS_HORAIRE_INVALIDE = "PAS_HORAIRE_INVALIDE"
    # Passage à 1 h refusé : ``params.count`` professeurs ont une plage à la demi-heure.
    PAS_HORAIRE_INCOMPATIBLE = "PAS_HORAIRE_INCOMPATIBLE"

    # Story 2.11 : format de saisie des dates (``DD/MM/YYYY`` ou ``YYYY/MM/DD``).
    FORMAT_DATE_INVALIDE = "FORMAT_DATE_INVALIDE"

    # Story 2.7 : absences datées d'un professeur (``params.field``, ``params.step_minutes``).
    ABSENCE_INVALIDE = "ABSENCE_INVALIDE"
    # Deux absences d'un même professeur se recouvrent : ``params`` décrit l'absence existante.
    ABSENCE_CHEVAUCHEMENT = "ABSENCE_CHEVAUCHEMENT"

    # Story 3.1 : mois de planification et sessions.
    MOIS_INVALIDE = "MOIS_INVALIDE"
    MOIS_DEJA_CREE = "MOIS_DEJA_CREE"
    # ``params.missing`` : ``rooms``, ``course_types``, ``teachers`` (professeurs actifs).
    CREATION_MOIS_IMPOSSIBLE = "CREATION_MOIS_IMPOSSIBLE"
    AUCUNE_SESSION = "AUCUNE_SESSION"
    # ``params`` : ``course_type`` (nom) et ``end_date`` (ISO).
    SESSION_HORS_MOIS = "SESSION_HORS_MOIS"
    # ``params`` : ``year`` et ``country_set`` (faux : pays non réglé, rien à charger).
    JOURS_FERIES_NON_CHARGES = "JOURS_FERIES_NON_CHARGES"
    # Résumés des onglets d'un mois et raison de « Générer le planning ».
    ONGLET_MOIS_SESSIONS = "ONGLET_MOIS_SESSIONS"
    ONGLET_MOIS_FERIES = "ONGLET_MOIS_FERIES"
    ONGLET_MOIS_AUCUN_FERIE = "ONGLET_MOIS_AUCUN_FERIE"
    ONGLET_MOIS_NON_GENERE = "ONGLET_MOIS_NON_GENERE"
    GENERATION_GROUPES_MANQUANTS = "GENERATION_GROUPES_MANQUANTS"

    # Sauvegarde distante (story 1.5) : journalisés par le service ``backup``.
    SAUVEGARDE_ENVOI_ECHOUE = "SAUVEGARDE_ENVOI_ECHOUE"
    SAUVEGARDE_COPIE_ECHOUEE = "SAUVEGARDE_COPIE_ECHOUEE"
    SAUVEGARDE_PURGE_ECHOUEE = "SAUVEGARDE_PURGE_ECHOUEE"
