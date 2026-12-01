# Epic 2 Context: Décrire l'établissement

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Le Responsable planning décrit une fois pour toutes, dans les cinq onglets de la page Établissement (Réglages · Types de cours · Salles · Professeurs · Jours fériés), le cadre stable de **l'établissement actif** : nom, pays, logo et seuil de dépassement, types de cours et leurs horaires fixes, salles, professeurs (niveaux, volume et disponibilités habituels) et jours fériés chargés depuis une source officielle puis corrigés. Une installation accueille plusieurs établissements (Alliances françaises) strictement isolés : tout ce que l'epic crée appartient à un seul établissement. Ce sont les **valeurs habituelles** que chaque mois recopiera à sa création (Epic 3) : sans elles, aucun mois ne peut être créé ni généré.

## Stories

- Story 2.1 : Régler l'établissement
- Story 2.2 : Gérer les salles
- Story 2.3 : Gérer les types de cours et leurs horaires
- Story 2.4 : Gérer les professeurs et leurs niveaux
- Story 2.5 : Saisir les disponibilités habituelles sur une grille
- Story 2.6 : Charger et corriger les jours fériés

## Requirements & Constraints

- **Isolation** : le Responsable planning ne voit et ne modifie jamais les données d'un établissement auquel son compte n'est pas rattaché ; régler ou modifier un établissement ne touche jamais un autre établissement. Pas de rôles en V1 : tout compte rattaché peut tout faire.
- **Établissement** : il existe déjà (créé par l'exploitant via la CLI, avec son nom) ; 2.1 règle nom, pays, zone (France) et seuil sur l'établissement actif. « Premier lancement » = établissement dont le pays n'est pas encore réglé.
- **Salles** : nom seul (non vide, unique dans l'établissement). Suppression confirmée par `AlertDialog`.
- **Types de cours** : nom, jours (lundi–samedi), heure de début, heure de fin, durée de session, volume horaire par groupe. Fin ≤ début ou aucun jour coché = refus. Incohérence volume/horaires = **avertissement non bloquant** (« 60 h prévues, horaires : 57 h »), jamais une erreur.
- **Seuil de dépassement** : pourcentage **entier** 0–100, 0 par défaut, commun à tous les professeurs ; hors bornes = refus avec un code.
- **Professeurs** : nom, niveaux autorisés, niveaux préférés (toujours inclus dans les autorisés, le serveur refuse sinon), volume habituel par mois. **Archivés, jamais supprimés** ; « (archivé) » visible. Anonymisation (cas d'usage exploitant) : remplace le nom, garde l'historique.
- **RGPD** : aucune coordonnée ni donnée personnelle sur un professeur ; aucun nom de professeur dans les journaux (identifiants seulement).
- **Disponibilités habituelles** : créneaux hebdomadaires lundi–samedi, 7 h–22 h, pas de 30 min.
- **Jours fériés** : le pays (indépendant de la langue) pilote le chargement des fériés officiels de l'année ; source et date de consultation affichées ; ajouts, suppressions et corrections manuels priment toujours ; source injoignable = bandeau Attention, saisie manuelle toujours possible.
- **Logo** : PNG ou SVG, 1 Mo au plus ; autre format ou trop lourd = refus clair.
- Textes en français via le catalogue ; navigateurs récents sur ordinateur, cible ≥ 1280 px.

## Technical Decisions

- **Multi-établissements (isolation en base partagée)** :
  - Toute nouvelle table métier de l'epic (`room`, `course_type`, `teacher`, `availability`, `holiday_load`, `holiday_override`…) porte `establishment_id` non nul, clé étrangère vers `establishment`. Un test existant sur les métadonnées SQLAlchemy échoue si une table l'oublie.
  - Routes métier sous `/api/establishments/{establishment_id}/…`, protégées par la dépendance `require_establishment` (déjà livrée) : compte non rattaché ou id inconnu = `404 ETABLISSEMENT_INTROUVABLE`, jamais 403.
  - Chaque méthode de dépôt reçoit `establishment_id` et filtre dessus ; une ligne d'un autre établissement est « introuvable », donc aucune référence (ex. disponibilité → professeur) ne peut viser un autre établissement. **Un test d'API par ressource** vérifie qu'un compte A ne lit ni n'écrit chez B.
  - Les contraintes d'unicité (nom de salle…) et l'unicité des chargements de fériés sont par établissement.
  - Chaque ligne de journal d'une requête métier porte `establishment_id`.
  - La table `establishment` existe (id, name, created_at) ; les réglages de 2.1 s'y ajoutent par migration.
- **Hexagonal** : règles et validations dans `server/src/edt/domain/` (bibliothèque standard seule) ; cas d'usage dans `application/` ; `sqlalchemy` seulement dans `adapters/db/`, `fastapi` seulement dans `web/`, sources de fériés dans `adapters/holidays/`. Contrat import-linter en CI. La SPA (`app/src/features/establishment`) n'évalue jamais une règle.
- **Nommage** : `teacher` (`allowed_levels`, `preferred_levels`, `planned_minutes`), niveaux `A1`…`C2`, `overtime_threshold_pct`. Identifiants entiers auto-incrémentés. Schéma modifié uniquement par migration Alembic commitée.
- **Temps** : heure locale sans fuseau ; dates ISO `AAAA-MM-JJ` ; heures et durées en **minutes entières** (540 = 9 h) ; jours ISO (1 = lundi). Horodatages techniques seuls en UTC.
- **Codes** : toute erreur, refus ou avertissement est un `{code, params}` déclaré une seule fois dans `domain/codes.py` (MAJUSCULES_SNAKE), libellé dans `i18n/fr.json` (test CI de couverture). Suffixes de paramètres : `_date`, `_minute`, `_minutes`, `_pct`.
- **API** : REST en `snake_case` ; 422 `{code, params, details}` pour une règle refusée ; listes renvoyées nues. Types SPA générés dans `app/src/api/schema.d.ts` (jamais édité à la main, régénéré après tout changement d'API, dérive vérifiée en CI) ; appels via openapi-fetch.
- **SPA** : établissement actif dans l'URL (`/e/{id}/etablissement`…), jamais dans un état global ni la session serveur ; données serveur via TanStack Query uniquement. Onglet ouvert dans l'URL. « Annuler » d'un Toast = appel serveur qui **restaure l'état précédent exact**, peut être refusé avec un code.
- **Logo** : stocké dans SQLite ; un SVG est converti en PNG à l'envoi, seul le PNG est conservé.
- **Jours fériés** : un adaptateur `HolidaySource` par source. France : `calendrier.api.gouv.fr/jours-feries/<zone>` (zone réglée sur l'établissement). Autres pays : Nager.Date v4 (`https://nagerholidays.com/api/v4/Holidays/<pays>/<année>`), fériés nationaux ou de la subdivision réglée seulement. Chargement sur demande, une fois par **`(établissement, pays, année)`** dans `holiday_load` (source + date de consultation). Corrections propres à chaque établissement, indexées par date, toujours prioritaires ; liste effective calculée uniquement par `effective(année)`. « Recharger » conserve les corrections. Adaptateurs testés sur réponses enregistrées, sans réseau en CI.
- **Autonomie des mois** : modifier l'établissement ne touche jamais un mois existant ; les mois copient ces valeurs à leur création.

## UX & Interaction Patterns

- **Page Établissement** (`/e/{id}/etablissement`) : cinq onglets, onglet dans l'URL ; chaque onglet porte une icône d'état (à faire, terminé, attention, bloquant) et un résumé accessible. Établissement sans pays : ouverture automatique sur Réglages, autres onglets « à faire ».
- **Marque** (déjà livrée comme sélecteur) : logo ≤ 32 px de haut + nom ; nom seul sans logo. 2.1 l'alimente : un nom ou logo modifié s'y reflète immédiatement.
- **Tableaux de configuration « comme Excel »** (types de cours, salles, professeurs) : édition dans la cellule, `Tab` cellule suivante, `Entrée` valide et ouvre une nouvelle ligne, `Échap` annule ; enregistrement à la validation ou en quittant la ligne, « ✓ Enregistré » et Toast « Annuler » 10 s ; ligne invalide gardée en édition avec l'erreur sous la cellule. Onglet vide : « Aucune salle. Ajouter une salle. ».
- **Enregistrement explicite** (bouton « Enregistrer ») pour Réglages et la grille de disponibilités.
- **Types de cours** : six cases de jours, colonne Cohérence en direct (« ✓ 60 h possibles » ou « 60 h prévues, horaires : 57 h »).
- **Sélecteur de niveaux** : six pastilles A1–C2, cycle non autorisé (pointillés) → autorisé (contour) → préféré (fond plein + étoile) → non autorisé ; flèches + `Espace`.
- **Professeurs** : résumé des disponibilités (« lun–ven 9 h–12 h · 15 h/sem. ») + bouton « Disponibilités » ; archivage via le menu de ligne ; case « Afficher les archivés ».
- **Grille de disponibilités** dans un `Sheet` : glisser coche/décoche selon la première cellule, clic = une cellule ; horaires des types de cours en hachures ; « Copier le lundi sur toute la semaine », « Tout effacer » ; confirmation à la fermeture sans enregistrer ; clavier complet (flèches, `Espace`, `Maj`+flèches), annonce « Mardi 9 h–9 h 30, disponible ».
- **Jours fériés** : sélecteur d'année, origine par date (« Source officielle », « Ajouté à la main », « Corrigé »), « Source : …, consulté le … », « Recharger depuis la source », bandeau « Source indisponible (dernière consultation : …). La saisie manuelle reste possible. ».
- État = couleur + icône + libellé ; dates et heures via `Intl` ; libellés extensibles de 30 % ; WCAG 2.2 AA. Maquette : `ux-designs/ux-emploi-du-temps-2026-11-29/mockups/key-etablissement.html` (antérieure au multi-établissements : l'URL et la marque-sélecteur priment).

## Cross-Story Dependencies

- S'appuie sur l'Epic 1 (terminé), dont la story 1.6 : tables `establishment` et `account_establishment`, dépendance `require_establishment`, routage SPA `/e/{id}/…`, marque-sélecteur, test de présence d'`establishment_id`. Aussi : authentification, coquille, jetons visuels, composants shadcn (Toast « Annuler », `Sheet`, `AlertDialog`, `Skeleton`), catalogue et registre des codes, CI.
- 2.1 pose la page à onglets réutilisée par 2.2–2.6 ; le pays et la zone réglés en 2.1 pilotent 2.6 ; nom et logo alimentent la marque.
- 2.5 dépend de 2.4 (ligne professeur) et affiche en repères les horaires de 2.3 ; la grille sera réutilisée par Professeurs du mois (Epic 3).
- L'avertissement « salle utilisée dans un planning existant » est livré par la story 4.5.
- Epic 3 en dépend : « Créer un mois » reste désactivé sans au moins une salle, un type de cours et un professeur ; création refusée (`JOURS_FERIES_NON_CHARGES`) si l'année des fériés n'a jamais été chargée pour l'établissement, sauf saisie manuelle confirmée.
- Export et effacement des données d'un seul établissement : epic 8, hors périmètre.
