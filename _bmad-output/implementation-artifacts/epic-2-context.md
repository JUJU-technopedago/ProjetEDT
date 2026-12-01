# Epic 2 Context: Décrire l'établissement

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Le Responsable planning décrit une fois pour toutes, dans les cinq onglets de la page Établissement (Réglages · Types de cours · Salles · Professeurs · Jours fériés), le cadre stable de son établissement : nom, pays, logo et seuil de dépassement, types de cours et leurs horaires fixes, salles, professeurs (niveaux, volume et disponibilités habituels) et jours fériés chargés depuis une source officielle puis corrigés. Ce sont les **valeurs habituelles** que chaque mois recopiera à sa création (Epic 3) : sans elles, aucun mois ne peut être créé ni généré.

## Stories

- Story 2.1 : Régler l'établissement
- Story 2.2 : Gérer les salles
- Story 2.3 : Gérer les types de cours et leurs horaires
- Story 2.4 : Gérer les professeurs et leurs niveaux
- Story 2.5 : Saisir les disponibilités habituelles sur une grille
- Story 2.6 : Charger et corriger les jours fériés

## Requirements & Constraints

- **Salles** : création, modification, suppression, avec un nom seul (non vide, unique). Suppression confirmée par `AlertDialog`.
- **Types de cours** : nom, jours (lundi–samedi), heure de début, heure de fin, durée de session, volume horaire par groupe. Fin ≤ début ou aucun jour coché = refus. Incohérence volume/horaires sur la durée de session = **avertissement non bloquant** recalculé à la lecture (« 60 h prévues, horaires : 57 h »), jamais une erreur.
- **Seuil de dépassement** : pourcentage **entier** 0–100, 0 par défaut, commun à tous les professeurs ; hors bornes = refus avec un code.
- **Professeurs** : nom, niveaux autorisés, niveaux préférés (toujours inclus dans les autorisés, le serveur refuse sinon), volume habituel par mois. **Archivés, jamais supprimés** ; un archivé n'est plus proposé mais reste visible avec « (archivé) ». Cas d'usage d'anonymisation : remplace le nom, garde l'historique.
- **RGPD** : aucune coordonnée ni autre donnée personnelle sur un professeur ; aucun nom de professeur dans les journaux (identifiants seulement).
- **Disponibilités habituelles** : créneaux hebdomadaires lundi–samedi, 7 h–22 h, pas de 30 min.
- **Jours fériés** : le pays de l'établissement (indépendant de la langue) pilote le chargement des fériés officiels de l'année ; source et date de consultation affichées ; ajout, suppression ou correction manuels qui priment toujours ; source injoignable = bandeau Attention, saisie manuelle toujours possible.
- **Logo** : PNG ou SVG, 1 Mo au plus ; autre format ou trop lourd = refus clair.
- Interface et textes en français, via le catalogue ; navigateurs récents sur ordinateur, cible ≥ 1280 px.

## Technical Decisions

- **Hexagonal** : règles et validations dans `server/src/edt/domain/` (bibliothèque standard seule) ; cas d'usage dans `application/` ; `sqlalchemy` seulement dans `adapters/db/`, `fastapi` seulement dans `web/`, sources de fériés dans `adapters/holidays/`. Contrat import-linter en CI. La SPA (`app/src/features/establishment`) ne fait qu'afficher et saisir, et ne réévalue jamais une règle (cohérence, préférés ⊂ autorisés, etc. calculés par le serveur).
- **Tables (glossaire)** : `establishment`, `room`, `course_type`, `teacher` (`allowed_levels`, `preferred_levels`, `planned_minutes`), `availability`, `holiday_load`, `holiday_override`. Niveaux `A1`…`C2`. Seuil : `overtime_threshold_pct`. Identifiants entiers auto-incrémentés. Schéma modifié uniquement par migration Alembic commitée.
- **Temps** : heure locale sans fuseau ; dates ISO `AAAA-MM-JJ` ; heures et durées en **minutes entières** (540 = 9 h) partout ; jours ISO (1 = lundi). Horodatages techniques seuls en UTC.
- **Codes** : toute erreur, refus ou avertissement est un `{code, params}`, codes déclarés une seule fois dans `domain/codes.py` (MAJUSCULES_SNAKE), libellés dans `i18n/fr.json` (test CI de couverture). Suffixes de paramètres : `_date`, `_minute`, `_minutes`, `_pct`.
- **API** : REST `/api/<ressources>` en `snake_case` ; erreurs `{code, params, details}` en 422 pour une règle refusée ; listes renvoyées nues. Types SPA générés dans `app/src/api/schema.d.ts` (jamais édité à la main ; régénérer après tout changement d'API, la CI vérifie la dérive) ; appels via openapi-fetch.
- **SPA** : données serveur via TanStack Query uniquement ; onglet ouvert dans l'URL. « Annuler » d'un Toast = appel serveur qui **restaure l'état précédent exact** (pas d'envoi différé) ; peut être refusé avec un code.
- **Logo** : stocké dans SQLite ; un SVG est converti en PNG à l'envoi, seul le PNG est conservé.
- **Jours fériés** : un adaptateur `HolidaySource` par source. France : `calendrier.api.gouv.fr/jours-feries/<zone>` (zone = réglage de l'établissement, ex. `metropole`, `alsace-moselle`). Autres pays : Nager.Date v4 (`https://nagerholidays.com/api/v4/Holidays/<pays>/<année>`), en ne retenant que les fériés nationaux ou de la subdivision réglée. Chargement sur demande, une seule fois par `(pays, année)` dans `holiday_load` (source + date de consultation). Corrections stockées à part, indexées par date seule, toujours prioritaires ; liste effective calculée uniquement par `effective(année)`. « Recharger » conserve les corrections. Adaptateurs testés sur réponses enregistrées, sans réseau en CI.
- **Autonomie des mois** : toute modification de l'établissement ne touche jamais un mois existant ; les mois copient ces valeurs à leur création. Archiver ne modifie aucun mois existant.

## UX & Interaction Patterns

- **Page Établissement** : cinq onglets, onglet ouvert dans l'URL ; chaque onglet porte une icône d'état (à faire, terminé, attention, bloquant) et un résumé en texte accessible. Premier lancement : ouverture automatique sur Réglages, autres onglets « à faire ».
- **Tableaux de configuration « comme Excel »** (types de cours, salles, professeurs) : édition dans la cellule, `Tab` cellule suivante, `Entrée` valide et ouvre une nouvelle ligne, `Échap` annule ; enregistrement à la validation ou en quittant la ligne, marque « ✓ Enregistré » et Toast « Annuler » 10 s ; ligne invalide gardée en édition avec l'erreur sous la cellule. Onglet vide : « Aucune salle. Ajouter une salle. ».
- **Enregistrement explicite** (bouton « Enregistrer ») pour les Réglages et la grille de disponibilités.
- **Types de cours** : six cases de jours, colonne Cohérence en direct (« ✓ 60 h possibles » ou « 60 h prévues, horaires : 57 h »).
- **Sélecteur de niveaux** : six pastilles A1–C2, cycle au clic non autorisé (pointillés) → autorisé (contour sarcelle) → préféré (fond plein + étoile) → non autorisé ; clavier flèches + `Espace`.
- **Professeurs** : résumé des disponibilités (« lun–ven 9 h–12 h · 15 h/sem. ») + bouton « Disponibilités » ; archivage via le menu de ligne ; case « Afficher les archivés ».
- **Grille de disponibilités** dans un `Sheet` modal : glisser coche/décoche selon l'état de la première cellule, clic = une cellule ; horaires des types de cours en hachures comme repères ; « Copier le lundi sur toute la semaine », « Tout effacer » ; avertissement à la fermeture sans enregistrer ; clavier complet (flèches, `Espace`, `Maj`+flèches), annonce « Mardi 9 h–9 h 30, disponible ».
- **Jours fériés** : sélecteur d'année, origine par date (« Source officielle », « Ajouté à la main », « Corrigé »), « Source : …, consulté le … », bouton « Recharger depuis la source », bandeau « Source indisponible (dernière consultation : …). La saisie manuelle reste possible. ».
- **Marque** : logo ≤ 32 px de haut + nom dans la barre latérale ; nom seul sans logo.
- Chaque état combine couleur, icône et libellé ; dates et heures via `Intl` ; libellés extensibles de 30 % ; WCAG 2.2 AA. Maquette de référence : `ux-designs/ux-emploi-du-temps-2026-11-29/mockups/key-etablissement.html`.

## Cross-Story Dependencies

- S'appuie sur l'Epic 1 (terminé) : authentification, coquille et barre latérale, jetons visuels, composants shadcn (Toast « Annuler », `Sheet`, `AlertDialog`, `Skeleton`), catalogue et registre des codes, CI.
- 2.1 pose la page à onglets et la barre d'onglets avec état réutilisées par 2.2–2.6 ; le pays et la zone réglés en 2.1 pilotent 2.6 ; le nom/logo alimentent la marque.
- 2.5 dépend de 2.4 (ligne professeur) et affiche en repères les horaires de 2.3 ; la même grille sera réutilisée par Professeurs du mois (Epic 3) avec la case « Enregistrer aussi comme disponibilités habituelles ».
- L'avertissement « salle utilisée dans un planning existant » à la suppression d'une salle est livré plus tard (story 4.5), quand les affectations de salle existeront.
- Epic 3 en dépend : « Créer un mois » reste désactivé tant qu'il n'existe pas au moins une salle, un type de cours et un professeur ; la création d'un mois est refusée (`JOURS_FERIES_NON_CHARGES`) si l'année des fériés n'a jamais été chargée, sauf saisie manuelle confirmée.
