# Epic 2 Context: Décrire l'établissement

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Le Responsable planning décrit une fois pour toutes, dans les cinq onglets de la page Établissement (Réglages · Types de cours · Salles · Professeurs · Jours fériés), le cadre stable de son établissement : réglages (nom, pays, région, logo, seuil, pas de saisie des horaires, format de saisie des dates), types de cours et horaires fixes, salles, professeurs (niveaux, volume, indisponibilités récurrentes, absences datées) et jours fériés chargés depuis une source officielle puis corrigés. Ce sont les « valeurs habituelles » que chaque mois recopiera à sa création ; sans elles, aucun mois ne peut être préparé ni généré.

## Stories

- Story 2.1 : Régler l'établissement
- Story 2.2 : Gérer les salles
- Story 2.3 : Gérer les types de cours et leurs horaires
- Story 2.4 : Gérer les professeurs et leurs niveaux
- Story 2.5 : Saisir les indisponibilités récurrentes sur une grille
- Story 2.6 : Charger et corriger les jours fériés
- Story 2.8 : Charger les jours fériés d'une région
- Story 2.9 : Régler le pas de saisie des horaires (30 min ou 1 h)
- Story 2.7 : Saisir les congés et les absences d'un professeur
- Story 2.11 : Choisir le format de saisie des dates
- Story 2.10 : Gérer les jours travaillés exceptionnels

## Requirements & Constraints

- **Salles :** nom obligatoire et unique ; suppression confirmée (l'avertissement « utilisée dans un planning » viendra quand les affectations existeront).
- **Types de cours :** nom, jours (lundi–samedi), début, fin, durée de session, volume par groupe. Une incohérence volume/horaires (« 60 h prévues, horaires : 57 h ») est un avertissement non bloquant ; fin ≤ début ou aucun jour coché est refusé.
- **Seuil de dépassement :** entier 0–100 %, 0 par défaut, commun à tous les professeurs.
- **Professeurs :** nom, niveaux autorisés et préférés (A1–C2, préférés toujours inclus dans les autorisés, refus serveur sinon), volume habituel par mois. Archivés, jamais supprimés ; anonymisation possible (nom remplacé, historique gardé). Aucun champ de coordonnées.
- **Indisponibilités récurrentes :** un professeur est disponible par défaut ; on dessine seulement ce qu'il ne peut jamais faire (lundi–samedi, 7 h–22 h).
- **Absences :** à n'importe quelles dates, y compris à cheval sur plusieurs mois ; un jour (journée entière par défaut ou plage horaire) ou une période (journées entières par défaut, heure de départ/retour possibles aux bornes). Aucun motif, aucun type : rien ne distingue un congé d'une indisponibilité ponctuelle. Fin qui ne suit pas le début → `ABSENCE_INVALIDE`.
- **Pas de saisie :** 30 min ou 1 h (30 par défaut) pour tout l'établissement ; valeur non alignée refusée ; passer à 1 h quand des plages à la demi-heure existent est refusé (`PAS_HORAIRE_INCOMPATIBLE`), jamais d'arrondi silencieux.
- **Format de saisie des dates :** JJ/MM/AAAA ou AAAA/MM/JJ (JJ/MM/AAAA par défaut) pour tout l'établissement ; autre valeur refusée (`FORMAT_DATE_INVALIDE`). Seuls les champs de saisie (absences, fériés ajoutés ou corrigés) suivent ce réglage ; une date mal formée est signalée sous le champ avant tout envoi ; le serveur reçoit toujours des dates ISO ; les dates affichées hors champ gardent leur forme lisible (« mer. 10 mars »).
- **Jours fériés :** chargés depuis une source fiable, source et date de consultation affichées ; ajout, suppression, correction possibles, les corrections priment ; source injoignable → bandeau Attention, saisie manuelle toujours possible. Régions ISO 3166-2 en plus des jours nationaux ; fêtes municipales manuelles. Jours travaillés exceptionnels (Chine) affichés et corrigeables comme les fériés.
- **RGPD :** seulement les noms des professeurs et leurs absences datées ; journaux sans nom de professeur.
- Interface en français, navigateur de bureau ≥ 1280 px.

## Technical Decisions

- **Hexagonal :** règles dans `domain/` (bibliothèque standard seule), cas d'usage dans `application`, base dans `adapters/db`, sources de fériés dans `adapters/holidays`, routes dans `web/` ; la SPA (`features/establishment`) ne fait qu'afficher et saisir. Types SPA générés depuis l'OpenAPI.
- **Isolation (AD-19) :** toute table métier porte `establishment_id` non nul (y compris `holiday_load`, `holiday_override`) ; routes sous `/api/establishments/{id}/…`, `404 ETABLISSEMENT_INTROUVABLE` hors appartenance ; dépôts toujours filtrés ; un test d'isolation par ressource.
- **Temps (AD-10) :** heure locale sans fuseau, dates ISO, heures et durées en minutes entières (`540` = 9 h), jours ISO (1 = lundi). Absence = intervalle semi-ouvert `[start_date start_minute, end_date end_minute)`, journée entière `0 → 1440`.
- **Tables (glossaire) :** `establishment` (`overtime_threshold_pct`, pays, zone/région, logo, `time_step_minutes`, `date_input_format`), `room`, `course_type`, `teacher` (`allowed_levels`, `preferred_levels`, `planned_minutes`, archivage), `weekly_unavailability`, `absence` (rattachée au professeur, jamais au mois), `holiday_load`, `holiday_override`.
- **Fériés (AD-12) :** un adaptateur `HolidaySource` par source — France : `calendrier.api.gouv.fr/jours-feries/<zone>` ; Japon : CSV du Cabinet Office (Shift_JIS) ; ailleurs et en repli : python-holidays embarqué en version figée (dates lunaires/islamiques estimées « à confirmer »). Chargement une fois par (établissement, pays, année) ; corrections stockées à part, indexées par date, toujours prioritaires ; une seule fonction `effective(année)` ; « Recharger » garde les corrections. Adaptateurs testés sur réponses enregistrées, aucun réseau en CI ni pendant la génération.
- **Persistance (AD-14) :** SQLite, migrations Alembic uniquement ; logo PNG/SVG ≤ 1 Mo stocké en base, SVG converti en PNG.
- **Codes (AD-9) :** le serveur renvoie `{code, params}` (registre `domain/codes.py`), textes dans `i18n/fr.json` ; erreurs `{code, params, details}` en 422 pour une règle métier.
- **Valeurs habituelles (AD-18) :** modifier l'établissement ne touche jamais un mois existant ; les mois copient professeurs, indisponibilités, seuil, fériés effectifs et horaires à leur création. Exception : les absences ne sont pas copiées, le mois lit celles qui recoupent ses dates.
- **SPA (AD-17) :** données serveur via TanStack Query seulement ; onglet ouvert dans l'URL ; « Annuler » = restauration serveur de l'état précédent exact.
- **Champ de date :** `<input type="date">` natif exclu (il suit la langue du navigateur et ne peut imposer un format) ; un composant de saisie de date dédié, partagé par le formulaire d'absence et l'onglet Jours fériés, applique le format réglé et convertit en ISO.

## UX & Interaction Patterns

- **Onglets avec état :** icône (à faire, terminé, attention, bloquant) et résumé texte sous le libellé ; un établissement sans pays s'ouvre sur Réglages ; « Créer un mois » reste désactivé sans au moins une salle, un type de cours et un professeur.
- **Tableaux comme Excel** (salles, types de cours, professeurs) : `Tab` cellule suivante, `Entrée` valide et ouvre une ligne, `Échap` annule ; enregistrement à la validation ou en quittant la ligne, « ✓ Enregistré », Toast « Annuler » 10 s ; ligne invalide gardée en édition avec l'erreur sous la cellule ; état vide « Aucune salle. Ajouter une salle. ».
- **Réglages :** formulaire à enregistrement explicite ; le nom met à jour la marque de la barre latérale (logo ≤ 32 px).
- **Sélecteur de niveaux :** six pastilles cycliques (non autorisé pointillé → autorisé contour sarcelle → préféré plein ★) ; flèches + `Espace`.
- **Grille des indisponibilités (`Sheet`) :** cellule cochée = indisponible ; glisser coche ou décoche selon la première cellule ; horaires des types de cours en hachures ; « Copier le lundi sur toute la semaine », « Tout effacer » ; enregistrement explicite, avertissement à la fermeture ; clavier complet, annonce « Mardi 9 h–9 h 30, indisponible » ; résumé de ligne « Toujours disponible » / « Indisponible : mar. 9 h–12 h » (+ N).
- **Absences (`Sheet`) :** à venir d'abord, passées repliées, « + Absence » ; « Un jour » / « Une période », « Journée entière » cochée par défaut, sinon « Part à » / « Revient à » ; puces modifiables, suppression par `AlertDialog` + Toast « Annuler ».
- **Jours fériés :** sélecteur d'année, origine de chaque date (« Source officielle », « Ajouté à la main », « Corrigé »), « Source : …, consulté le … », « Recharger depuis la source », bandeau « Source indisponible (dernière consultation : …). La saisie manuelle reste possible. ».
- Au plus un `Sheet` à la fois ; seul un `AlertDialog` peut le recouvrir. Chaque état combine couleur, icône et libellé ; WCAG 2.2 AA.

## Cross-Story Dependencies

- Repose sur l'epic 1 : établissement actif dans l'URL (`/e/{id}/…`), coquille, catalogue, contrat d'API généré.
- 2.5 et 2.7 dépendent de 2.4 ; **2.9 doit être faite avant 2.7** (les heures d'absence et la grille suivent le pas) ; **2.11 se fait juste après 2.7 et avant 2.10** : elle remplace les champs de date de 2.7 et de 2.6 par le champ dédié ; 2.8 et 2.10 prolongent 2.6 ; **2.10 doit être faite avant l'epic 4** (la règle de génération d'un jour travaillé exceptionnel est fixée dans sa spec).
- Epic 3 consomme ces valeurs habituelles : la création d'un mois copie professeurs, indisponibilités, seuil, fériés effectifs et horaires, et est refusée si l'année de fériés n'est pas chargée (`JOURS_FERIES_NON_CHARGES`) ; la story 3.4 réutilise le formulaire d'absence de 2.7 (avec le champ de date de 2.11).
- Story 4.5 ajoute l'avertissement de suppression d'une salle utilisée ; une absence saisie ici sur un mois déjà généré déclenche le remplacement (epic 7).
