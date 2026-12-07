---
title: 'Story 2.9 : Régler le pas de saisie des horaires (30 min ou 1 h)'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_commit: '1bdbe0faa1a4e1d175fa2c1ba12c6b023eb9536d'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-5-saisir-les-indisponibilites-recurrentes-sur-une-grille.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** La grille des indisponibilités (2.5) se saisit toujours par demi-heures (30 lignes de 7 h à 22 h), alors que beaucoup d'établissements raisonnent à l'heure. Les absences (2.7) devront suivre le même rythme.

**Approach:** Un réglage d'établissement « Pas de saisie des horaires », 30 min ou 1 h (`time_step_minutes`, 30 par défaut), dans l'onglet Réglages. La grille et la validation serveur des plages suivent ce pas (décision de Julien, 2026-12-06).

## Boundaries & Constraints

**Always:**
- Valeurs permises : 30 ou 60. Toute autre valeur → 422 `PAS_HORAIRE_INVALIDE`.
- Les établissements existants passent à 30 (valeur par défaut de la migration) : rien ne change pour eux.
- Pas à 1 h : la grille montre 15 lignes (7 h–22 h) ; le serveur refuse une plage dont le début ou la fin n'est pas sur l'heure (`INDISPONIBILITE_INVALIDE`, `step_minutes: 60`).
- **Jamais d'arrondi silencieux :** passer à 1 h alors qu'au moins un professeur a une plage à la demi-heure → 409 `PAS_HORAIRE_INCOMPATIBLE` `{count}` (professeurs concernés, archivés compris, puisqu'ils peuvent être réactivés) ; le message invite à corriger leurs grilles d'abord. Repasser à 30 min est toujours permis.
- Le pas est lu de l'établissement par le serveur et par la SPA ; aucune constante en double ne reste.
- Isolation par établissement (AD-19).

**Never:**
- Pas de saisie des absences ici (story 2.7, qui suivra ce pas).
- Pas d'autre pas (15 min, 45 min…), pas de bornes 7 h–22 h réglables.
- Les horaires fixes des types de cours (2.3) ne sont pas soumis au pas ; leur hachurage dans la grille reste calculé par chevauchement.

## I/O & Edge-Case Matrix

| Scénario | Entrée / état | Résultat | Erreur |
|---|---|---|---|
| Défaut | établissement existant après migration | `time_step_minutes = 30`, grille de 30 lignes | — |
| Passer à 1 h | aucune plage à la demi-heure | réglage enregistré ; grille de 15 lignes | — |
| Valeur interdite | 45 | 422 | `PAS_HORAIRE_INVALIDE` |
| Passage refusé | 2 professeurs (dont 1 archivé) ont une plage 9 h 30–11 h | 409, réglage inchangé | `PAS_HORAIRE_INCOMPATIBLE` `{count: 2}` |
| Plage non alignée | pas 1 h, plage 9 h–10 h 30 | 422 | `INDISPONIBILITE_INVALIDE` `{field: end_minute, step_minutes: 60}` |
| Retour à 30 min | pas 1 h | toujours permis | — |

</frozen-after-approval>

## Code Map

- `server/src/edt/adapters/db/models.py` (`EstablishmentRow`, à côté d'`overtime_threshold_pct`) et migration `0009_time_step.py` : colonne `time_step_minutes` INTEGER NOT NULL `server_default 30`, CHECK `IN (30, 60)`. Faire passer les tests à révision figée à `0009`.
- `server/src/edt/domain/establishment.py` : `EstablishmentSettings`, `validate_settings` (ajouter le pas, `PAS_HORAIRE_INVALIDE`), constantes `TIME_STEPS = (30, 60)`. `domain/codes.py` : `PAS_HORAIRE_INVALIDE`, `PAS_HORAIRE_INCOMPATIBLE`. `domain/ports.py` : `Establishment.time_step_minutes`.
- `server/src/edt/domain/unavailability.py` : `UNAVAILABILITY_STEP_MINUTES` disparaît ; `validate_unavailability(value, step_minutes)` et `_refuse` portent le pas reçu. Ajouter `aligned(slots, step)` pour le contrôle de compatibilité.
- `server/src/edt/application/establishments.py` (`update_settings`) : avant d'enregistrer un passage à 60, compter les professeurs de l'établissement (archivés compris) ayant une plage non alignée → `PAS_HORAIRE_INCOMPATIBLE`. `application/teachers.py` (`replace_unavailability`) : passer le pas de l'établissement.
- `server/src/edt/adapters/db/repositories.py` : lecture/écriture du pas ; requête des plages de l'établissement pour le comptage.
- `server/src/edt/web/establishment_settings.py` : `SettingsRequest` et `SettingsResponse` gagnent `time_step_minutes` (requis dans la requête, comme les autres champs du PUT) ; 409 documenté. Régénérer `app/src/api/schema.d.ts`.
- SPA : `SettingsForm.tsx` (champ « Pas de saisie des horaires », deux options, refus 409 affiché sous le champ avec le nombre) ; `unavailability.ts` (la constante devient un paramètre : `GRID_ROWS`, `cellStart`, `gridOf`, `slotsOf`, `isFullHour`, `cellLabel`) ; `UnavailabilityGrid.tsx`, `UnavailabilitySheet.tsx` (lisent le pas des réglages via `useSettings`).
- `i18n/fr.json` : libellés du champ, textes des deux codes.

## Tasks & Acceptance

**Execution:**
- [x] `server/src/edt/adapters/db/models.py`, migration `0009` -- colonne `time_step_minutes` -- stockage du réglage.
- [x] `server/src/edt/domain/establishment.py`, `codes.py`, `ports.py`, `unavailability.py` -- validation du pas et des plages selon le pas -- règle.
- [x] `server/src/edt/application/establishments.py`, `teachers.py`, `adapters/db/repositories.py`, `web/establishment_settings.py` -- contrôle `PAS_HORAIRE_INCOMPATIBLE`, pas transmis à la validation, API -- cas d'usage.
- [x] `app/src/features/establishment/SettingsForm.tsx`, `unavailability.ts`, `UnavailabilityGrid.tsx`, `UnavailabilitySheet.tsx`, `i18n/fr.json`, `schema.d.ts` -- champ et grille paramétrée -- interface.
- [x] Tests serveur (une ligne de la matrice par test, colonne exacte de la migration, isolation) et SPA (champ Réglages, refus 409 avec le nombre, grille de 15 lignes à 1 h et de 30 à 30 min, plages envoyées sur l'heure).

**Acceptance Criteria:**
- Given un établissement réglé à 1 h, when j'ouvre la grille d'un professeur, then elle a 15 lignes (7 h–8 h … 21 h–22 h) et un glisser envoie des plages sur l'heure.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat et restauration passent.

## Implementation Notes

- **Stockage** : `establishment.time_step_minutes` INTEGER NOT NULL `server_default '30'`, `CHECK time_step_minutes IN (30, 60)` (`ck_establishment_time_step_minutes_allowed`), migration `0009` ; révisions figées des tests passées à `0009`. La contrainte « multiples de 30 » de `weekly_unavailability` reste (plus faible que le pas, jamais plus forte).
- **Domaine** : `TIME_STEPS = (30, 60)`, `DEFAULT_TIME_STEP_MINUTES = 30` ; `validate_settings(..., *, time_step_minutes=30)` refuse tout ce qui n'est pas l'entier 30 ou 60 (`bool`, `60.0`, texte compris) avec `PAS_HORAIRE_INVALIDE {allowed}`. `validate_unavailability(value, step_minutes)` ; `aligned(slots, step)`. `UNAVAILABILITY_STEP_MINUTES` supprimé.
- **Application** : `update_settings` compte, via `TeacherRepository.list` (archivés compris, plages chargées en une requête), les professeurs dont une plage n'est pas sur le nouveau pas → `TimeStepConflictError(count)` → `409 PAS_HORAIRE_INCOMPATIBLE {count}` ; rien n'est écrit. `TeacherService` reçoit désormais toujours le dépôt des établissements (obligatoire) et passe `establishment.time_step_minutes` à la validation.
- **API** : `SettingsRequest.time_step_minutes` requis (valeur brute, le domaine juge, comme le seuil) ; `SettingsResponse.time_step_minutes: 30 | 60` ; 409 documenté sur `PUT …/settings`.
- **SPA** : `unavailability.ts` prend le pas en paramètre (`gridRows(step)`, `cellStart/cellEnd/isFullHour(row, step)`, `emptyGrid/gridOf/slotsOf/hatchedGrid(…, step)`, `moveCell(cell, key, rows)`, `cellLabel(cell, step, on, hatched)`). `UnavailabilityGrid` reçoit `step`. `UnavailabilitySheet` lit le pas par `useSettings` (panneau « Chargement des réglages… » en attendant) et recrée l'éditeur si le pas change (`key={step}`). `SettingsForm` : `fieldset` « Pas de saisie des horaires » à deux boutons radio ; `refusal(error, statuses)` accepte 409 pour ce formulaire, message sous le champ.

## Spec Change Log

## Review Triage Log

Revue 1 (2026-12-06, Blind Hunter = BH, Edge Case Hunter = ECH, Verification Gap = VG).

| # | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|
| 1 | BH, ECH : le contrôle d'alignement tourne à chaque enregistrement des Réglages (tous les professeurs relus ; 409 sur un simple changement de nom si des plages non alignées existent déjà) | medium | `update_settings` appelle `self._teachers.list(...)` sans condition (`establishments.py:190`). Le contrôle n'a de sens qu'au passage de 30 à 60. | patch |
| 2 | BH : valeurs par défaut du pas dans `validate_settings` et `EstablishmentSettings` | low | Un appelant qui oublie le pas remettrait un établissement à 60 sur 30 sans le dire ; l'API le rend déjà obligatoire. Suppression directe. | patch |
| 3 | BH : l'aide du champ promet les heures d'absence (story 2.7, pas encore livrée) | low | `timeStepHint` : « … et des heures d'absence. » Correction directe du texte. | patch |
| 4 | BH : un professeur avec plusieurs plages non alignées compte une seule fois : non testé | low | Le compte repose sur `sum(not aligned(...))` par professeur ; une assertion. | patch |
| 5 | BH, ECH, VG : course entre le contrôle et l'écriture (plage à la demi-heure enregistrée au même instant que le passage à 1 h) | low | Deux transactions distinctes ; il faut deux écritures simultanées sur le même établissement (un seul Responsable planning). Le correctif touche les transactions du dépôt. | rejeté |
| 6 | BH, ECH : la grille à 1 h arrondit en silence une plage non alignée | low | Inaccessible hors de la course n° 5 : le serveur refuse le passage à 1 h tant qu'une plage n'est pas alignée. | rejeté |
| 7 | BH, ECH : le pas qui change pendant qu'une grille est ouverte (remontage sans confirmation, refus 422 générique) | low | Le pas ne change que depuis l'onglet Réglages, pendant que la grille est fermée ; seul un autre utilisateur simultané le déclencherait. | rejeté |
| 8 | BH, ECH : `step` typé `number` et non `30 \| 60` dans la grille | low | Seules les valeurs 30 et 60 arrivent du serveur ; aucun appelant n'en passe d'autre. | rejeté |
| 9 | VG, BH : états « chargement » et « erreur » de la grille non testés ; pas de bouton Réessayer | low | Requête de Réglages déjà chargée par la page ; React Query relance seul. | rejeté |
| 10 | BH : tests absents (422 `PAS_HORAIRE_INVALIDE` dans la SPA, disparition du 409, nom de la contrainte, `TeacherNotFoundError`) | low | 422 inaccessible depuis deux boutons radio ; les autres sont mineurs ou déjà couverts côté serveur. | rejeté |
| 11 | BH : texte du 409 propre au passage à 1 h | false | Le code n'est émis que pour le passage à 1 h (spec). | rejeté |
| 12 | BH : tous les 409 du formulaire affichés en ligne | low | `PUT /settings` ne renvoie que ce 409. | rejeté |
| 13 | BH : tests de `TeachersPanel` répétitifs | low | Cosmétique. | rejeté |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
