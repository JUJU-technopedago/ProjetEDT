---
title: 'Story 2.3 : Gérer les types de cours et leurs horaires'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_commit: 'd1d62c49b4074bf7df579acb992b89f67b446991'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-2-gerer-les-salles.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** L'onglet Types de cours n'affiche qu'un état vide : le Responsable planning ne peut pas décrire ses types de cours (nom, jours, horaires fixes, durée de session, volume par groupe) ni voir si le volume prévu tient dans les horaires, alors que chaque session (Epic 3) en dépend (FR-2, UX-DR11, UX-DR12, AD-10, AD-11).

**Approach:** Ajouter la table `course_type` et son API sur le modèle des salles (2.2 : même unicité du nom, même tri, même restauration pour « Annuler »), un contrôle de cohérence volume/horaires calculé par le domaine et renvoyé en avertissement `{code, params}` non bloquant, et l'onglet Types de cours sur le tableau éditable de 2.2, étendu aux cellules jours, heure et nombre.

## Boundaries & Constraints

**Always:**
- **Décisions (2026-12-05) :** durée de session en **semaines entières** (`session_weeks`, comme la maquette ; l'Epic 3 déduira la date de fin = début + N semaines) ; Cohérence **recalculée par le serveur pendant la saisie** : `POST …/course-types/coherence` reçoit le brouillon (jours, début, fin, durée, volume ; champs partiels ou invalides → réponse sans avertissement, `coherence: null`) et renvoie `{code, params}` ; la SPA l'appelle après un court délai (≈ 300 ms) à chaque modification d'une ligne, sans enregistrer, et affiche le dernier résultat reçu pour le brouillon courant.
- **Reprises de 2.2 :** nom unique insensible à la casse et aux accents (`fold`, colonne `name_key`), 1–40 caractères ; liste en ordre alphabétique naturel ; une ligne ajoutée garde sa place jusqu'au prochain affichage ; création, modification et suppression (après `AlertDialog`) offrent « Annuler » 10 s par `POST …/{id}/restore {expected, previous}` (compare-and-set sur **l'état complet** de la ligne, recréation au même id, refus `ANNULATION_IMPOSSIBLE`) ; isolation A/B par route ; salle/type d'un autre établissement → 404 `RESSOURCE_INTROUVABLE`.
- **Table `course_type`** (migration `0005`, `AUTOINCREMENT`) : `id`, `establishment_id` (non nul, FK), `name`, `name_key`, `weekdays` (jours ISO 1–6, stockage au choix de l'implémentation, renvoyés triés sans doublon), `start_minute`, `end_minute` (minutes depuis minuit, 0–1440), `session_weeks`, `planned_minutes` (volume par groupe), `created_at`, `updated_at`.
- **Règles (domaine, `domain/course_types.py`)** : au moins un jour (`JOURS_COURS_VIDE`) ; jours dans 1–6 ; `end_minute > start_minute` (`HORAIRE_COURS_INVALIDE`) ; durée de session entière 1–52 (`DUREE_SESSION_INVALIDE`) ; volume entier 1–60 000 minutes (`VOLUME_COURS_INVALIDE`) ; nom (`NOM_TYPE_COURS_INVALIDE`, `NOM_TYPE_COURS_DEJA_UTILISE`). Chaque refus porte le champ visé pour l'erreur sous la bonne cellule.
- **Cohérence (domaine, fonction pure)** : `possible = nombre de jours × (fin − début) × durée de session` (sans jours fériés, qui relèvent du mois). Égalité → `COHERENCE_OK {planned_minutes}` ; sinon avertissement `VOLUME_INCOHERENT {planned_minutes, possible_minutes}`. Jamais bloquant ; renvoyée dans chaque type de cours (`coherence: {code, params}`).
- **API** sous `/api/establishments/{establishment_id}/course-types` : `GET`, `POST` (201), `PUT /{id}` (remplace tous les champs), `DELETE /{id}` (204), `POST /{id}/restore`. Champs en `snake_case`, temps en minutes entières.
- **Onglet :** `done` « 2 types de cours » (`ONGLET_TYPES_COURS_FAIT {count}`) dès un type, sinon `todo`.
- **Tableau (SPA)** : colonnes Nom, Jours (six boutons bascule L M M J V S, `aria-pressed`, nom accessible « lundi »… via `Intl`), Début, Fin (`input type="time"`), Durée de session (nombre + « semaines »), Volume par groupe (heures, décimales acceptées, envoyé en minutes), Cohérence. Les nouvelles sortes de cellules s'ajoutent à `EditableTable` sans changer le comportement des salles. Heures et durées affichées via `Intl` (« 9 h 00 », « 60 h »). État vide « Aucun type de cours. Ajouter un type de cours. ».
- Textes dans `i18n/fr.json`, codes au registre, `schema.d.ts` régénéré.

**Never:** sessions, séances, jours fériés dans le calcul ; plusieurs plages horaires par type ou horaires différents selon le jour ; dimanche ; avertissement « type utilisé dans un planning » ; évaluation d'une règle ou de la cohérence par la SPA.

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Cohérent | « Intensif matin », lun–ven, 540–720, 4 semaines, 3600 min | 201, Cohérence « ✓ 60 h possibles », onglet « 1 type de cours » | — |
| Incohérent | mar + jeu, 1080–1200, 4 semaines, 1200 min (20 h) | enregistré, avertissement « 20 h prévues, horaires : 16 h » | — |
| Cohérence en direct | ligne en édition, fin passée de 720 à 705 (non enregistrée) | après le délai, « 60 h prévues, horaires : 55 h » (5 × 165 min × 4), aucune écriture | brouillon incomplet → colonne vide |
| Aucun jour | `weekdays: []` | ligne gardée en édition, erreur sous Jours | 422 `JOURS_COURS_VIDE` |
| Fin ≤ début | 720–540 ou 540–540 | erreur sous Fin | 422 `HORAIRE_COURS_INVALIDE` |
| Durée / volume hors bornes | 0 ou 53 semaines ; 0 min | erreur sous la cellule | 422 `DUREE_SESSION_INVALIDE` / `VOLUME_COURS_INVALIDE` |
| Doublon | « intensif MATIN » existe | erreur sous Nom | 422 `NOM_TYPE_COURS_DEJA_UTILISE` |
| Annuler une modification | horaires changés puis Annuler | état complet précédent rétabli | ligne modifiée entre-temps → `ANNULATION_IMPOSSIBLE` |
| Annuler une suppression | après `AlertDialog` | recréé avec le même id et tous ses champs | nom repris → `ANNULATION_IMPOSSIBLE` |
| Isolation | compte non rattaché à 2 | toutes les routes `…/2/course-types…` → 404 `ETABLISSEMENT_INTROUVABLE` | — |

</frozen-after-approval>

## Code Map

- `_bmad-output/implementation-artifacts/spec-2-2-gerer-les-salles.md` -- modèle complet (Implementation Notes, Review Triage Log : pièges déjà corrigés à ne pas réintroduire).
- `server/src/edt/domain/rooms.py`, `domain/text.py` (`fold`, `natural_key`), `domain/ports.py` (`Room`, `RoomRepository`, `NameTakenError`, `RestoreConflictError`, `RoomNotFoundError` : généraliser plutôt que dupliquer si c'est direct), `domain/codes.py`, `domain/establishment.py` (`tab_statuses(settings, *, room_count)`, `TAB_COURSE_TYPES` : ajouter un compte nommé obligatoire).
- `server/src/edt/adapters/db/models.py` (`RoomRow`), `repositories.py` (`SqlRoomRepository`, `_lock_for_write`, `restore` avec `sqlite_sequence`), migration `0004_room.py` → `0005`, `down_revision="0004"` ; tests à révision figée : `test_backup.py`, `test_backup_remote.py`, `test_establishments.py`.
- `server/src/edt/application/rooms.py`, `application/establishments.py` (`tabs`) ; `web/rooms.py` (routeur, `RestoreRequest`), `web/app.py` (services), `cli.py` (construction d'`EstablishmentService`).
- `server/tests/test_rooms.py` -- fixtures `lyon`, `deux_etablissements`, helpers d'isolation à réutiliser.
- `app/src/features/establishment/EditableTable.tsx` -- `EditableColumn.kind: 'text'` à étendre (`days`, `time`, `number`, colonne en lecture seule pour Cohérence) ; garder intacts : focus sur refus seulement après `Entrée`, saisie gardée pendant l'envoi, `handleDelete` qui abandonne le brouillon, région `role="status"` permanente.
- `app/src/features/establishment/RoomsPanel.tsx`, `rooms-api.ts`, `RoomsPanel.test.tsx` (`fakeRooms`, `gate`) -- modèles du panneau, des hooks et des tests ; `EstablishmentPage.tsx` (`EMPTY_TEXTS`, `TabsContent`).
- `app/src/i18n.ts` (pluriels), `lib/format.ts` (formats `Intl`), `components/toasts.ts`.

## Tasks & Acceptance

**Execution:**
- [x] `server/src/edt/domain/` (`course_types.py`, `ports.py`, `codes.py`, `establishment.py`), `i18n/fr.json` -- règles, cohérence, codes, onglet.
- [x] `server/src/edt/adapters/db/` -- `CourseTypeRow`, dépôt, migration `0005`.
- [x] `server/src/edt/application/course_types.py`, `application/establishments.py`, `web/course_types.py`, `web/app.py`, `cli.py` ; `app/src/api/schema.d.ts` régénéré.
- [x] `app/src/features/establishment/` -- `EditableTable` (nouvelles cellules), `CourseTypesPanel`, `course-types-api.ts`, `EstablishmentPage.tsx`.
- [x] Tests -- serveur : une ligne de la matrice par test, cohérence (égalité, moins, plus), isolation A/B par route, `restore` dans les trois cas ; SPA : saisie complète au clavier, bascule des jours au clavier, erreur sous la bonne cellule, Cohérence affichée, Annuler, suppression ; non-régression des salles.

**Acceptance Criteria:**
- Given un établissement réglé, when je saisis « Intensif matin » (lun–ven, 9 h–12 h, 4 semaines, 60 h) au clavier seul, then la ligne est enregistrée, Cohérence affiche « ✓ 60 h possibles » et l'onglet passe à « ✓ 1 type de cours ».
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent.

## Implementation Notes

- **Champ refusé** : chaque refus du domaine porte `params.field` (`name`, `weekdays`, `start_minute`, `end_minute`, `session_weeks`, `planned_minutes`) ; `EditableTable` le préfère à `fieldOfCode` (les salles, sans `field`, ne changent pas). Fin ≤ début → `end_minute` ; début vide ou hors 0–1440 → `start_minute`.
- **Code ajouté hors liste** : `JOURS_COURS_INVALIDE` (jour hors 1–6, requête forgée seulement : la SPA n'offre que lundi–samedi).
- **Nombres** : `start_minute`, `end_minute`, `session_weeks`, `planned_minutes` acceptent `int | float | null` en entrée ; le domaine juge (entier, bornes) et désigne le champ, au lieu d'un `REQUETE_INVALIDE` sans cellule. La SPA envoie `null` pour une cellule vide ou illisible, le volume saisi en heures (virgule acceptée) arrondi à la minute.
- **Stockage des jours** : `weekdays` en texte « 1,2,5 » (triés, sans doublon) ; contraintes `CHECK` sur horaires, durée et volume en base aussi.
- **Restore** : `expected` et `previous` passent par la validation du domaine (état invalide → `ANNULATION_IMPOSSIBLE`) ; compare-and-set sur l'état complet (`CourseTypeFields`), recréation au même id bornée par `sqlite_sequence` de `course_type`. `_lock_for_write` réutilisé tel quel.
- **Cohérence en direct** : `POST …/course-types/coherence` (`CourseTypeDraft`, champs optionnels) → `{coherence: {code, params} | null}` ; `useDraftCoherence` attend 300 ms et n'affiche que le résultat du brouillon courant (rien pendant l'attente), pas de requête pour une ligne entièrement vide. Ligne enregistrée et non modifiée : cohérence renvoyée avec le type.
- **`EditableTable`** : nouveaux genres `days` (groupe à un arrêt de tabulation, flèches gauche/droite, `Espace` bascule, `Entrée`/`Échap` gardent leur rôle de ligne), `time`, `number` (+ `suffix`, `label` accessible avec l'unité) et colonne `display` (lecture seule, `render({row, draft, dirty})`).
- **Mise en forme** : `formatDuration` (« 60 h », « 55 h 30 », « 45 min ») et `formatWeekday` dans `lib/format.ts` ; `codeText` met en forme les paramètres `…_minutes` (durée) et `…_minute` (heure). Les heures restent saisies dans `input type="time"` (affichage du navigateur), aucune heure n'est affichée hors cellule.
- Révision figée des tests passée à `0005` (`test_backup.py`, `test_backup_remote.py`, `test_establishments.py`).

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | blind, verif | Colonne Cohérence vidée 300 ms à chaque frappe (clignotement) ; garde « brouillon courant » non testée | medium | `useDraftCoherence` renvoie `undefined` tant que `debounced !== key` ; l'implémentation le signale elle-même | patch |
| 2 | verif, blind | Onglet Types de cours jamais testé au niveau de la page (`?onglet=types-de-cours`, résumé « terminé, N types de cours ») | medium | `EstablishmentPage.test.tsx` inchangé, aucune route `course-types` dans son faux serveur | patch |
| 3 | blind, edge | Pydantic en mode souple : `true` ou `"540"` acceptés et convertis avant le domaine | low | `Number = int \| float \| None`, `list[int]` ; même correctif qu'en 2.1 (#5) | patch |
| 4 | blind | `weekdays` absent ou `null` → `REQUETE_INVALIDE` sans `params.field` | low | Seul champ non nullable de `CourseTypeRequest` ; correction directe | patch |
| 5 | blind, edge | `numberOf` accepte `0x10`, `1e2` ; une seule virgule remplacée | low | `Number()` sur le texte brut ; correction directe par motif | patch |
| 6 | blind, verif | Branche `_minute` → heure sans appelant ; formats des paramètres (`VOLUME_COURS_INVALIDE` « entre 1 min et 1 000 h ») non testés | low | Aucun code ne porte de paramètre `*_minute` ; suppression + test direct | patch |
| 7 | blind | Cellule Jours : `role="group"` avec tabindex mobile, l'usage ARIA est `toolbar` | low | `DaysCell` ; correction directe du rôle | patch |
| 8 | blind | Fin à 24:00 enregistrable par l'API mais illisible dans `input type="time"` | low | Bornes 0–1440 voulues par la spec ; l'interface ne peut pas la produire | rejet (low) |
| 9 | blind | Échec du calcul de cohérence en direct silencieux | low | Colonne vide comme un brouillon incomplet ; ajout d'état = complexité | rejet (low) |
| 10 | blind | « 1 h prévues » / « 45 min possibles » non accordés | low | Volumes réalistes ≥ 2 h | rejet (low) |
| 11 | blind | Arrondi silencieux du volume à la minute (16,51 h → 16,52 h) | low | Spec : minutes entières ; écart ≤ 30 s | rejet (low) |
| 12 | blind | Tests absents : Annuler une création (SPA), 404 pendant l'édition (SPA), PUT identique sans `updated_at` | low | Chemins communs couverts par `EditableTable` et 2.2 | rejet (low) |
| 13 | blind, edge | Recréation par requête forgée d'un id supprimé dans un autre établissement | low | carried : 2.2 #11, même code | rejet (low) |
| 14 | edge | `restore` avec `expected` non nul sur un id jamais attribué → 422 au lieu de 404 | low | Requête forgée ; refus quand même | rejet (low) |
| 15 | edge | Id de chemin ≥ 2⁶³ → 500 | low | carried : 2.2 #15 | rejet (low) |
| 16 | edge | Toute `IntegrityError` → « nom déjà utilisé » | low | carried : 2.2 #13 | rejet (low) |
| 17 | impl | Heures affichées « 09:00 » dans les champs, pas « 9 h 00 » | low | Format natif d'`input type="time"`, réglé par le navigateur ; aucune heure hors des champs | rejet (low) |
| 18 | blind | Diff sans `schema.d.ts` ni spec | false | Exclusions voulues : fichier généré, vérifié sans dérive ; spec réservée au chasseur de cas limites | rejet |
| 19 | blind | Migration 0005 et modèle écrits deux fois sans contrôle | false | `test_migrations.py` exécute `compare_metadata` | rejet |
| 20 | vérif. locale | `establishments.test.tsx` « un seul établissement » échoue ~1 fois sur 4 (`localStorage` lu avant l'écriture) | medium | Test de la story 1.6, fichiers non touchés ici : préexistant | defer |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
