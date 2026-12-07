---
title: "Story 2.7 : Saisir les congés et les absences d'un professeur"
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_commit: '95c8d40ba3787bb0f71c320eea5b3e6bbd8598a6'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-9-regler-le-pas-de-saisie-des-horaires.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** On ne peut pas encore noter qu'un professeur est absent à des dates précises (congés, rendez-vous, formation). Sans cela, la génération lui attribuerait des séances pendant ses congés.

**Approach:** Une table `absence` rattachée au professeur (jamais au mois), saisie dans un `Sheet` « Absences » ouvert depuis sa ligne dans Établissement › Professeurs. Le formulaire est « Un jour » ou « Une période », journée entière par défaut. Les heures suivent le pas de l'établissement (story 2.9). Aucun motif ni type (NFR10).

## Boundaries & Constraints

**Always:**
- Intervalle semi-ouvert `[start_date start_minute, end_date end_minute)` (AD-10). Journée entière = `0 → 1440`. « Une période » du 3 au 14 mars = `(03, 0) → (14, 1440)`. « Part à 13:00 » le 3 = `start_minute 780`. « Revient à 13:00 » le 14 = `end_minute 780` (exemple des critères de l'epic, qui prime sur celui de l'architecture).
- La fin doit suivre strictement le début, sinon 422 `ABSENCE_INVALIDE` `{field}` (`end_date` ou `end_minute`). L'erreur s'affiche sous le champ concerné.
- Une heure saisie est un multiple du pas de l'établissement (30 ou 60), sinon 422 `ABSENCE_INVALIDE` `{field, step_minutes}`. Passer le pas à 1 h compte aussi les professeurs qui ont une absence à la demi-heure (409 `PAS_HORAIRE_INCOMPATIBLE`, règle de la 2.9 : jamais d'arrondi silencieux).
- Une période à cheval sur plusieurs mois ou années est stockée une seule fois.
- Le `Sheet` montre les absences à venir d'abord, triées par date, et les passées repliées. Le bouton « + Absence » ouvre le formulaire. Les puces s'affichent sous ces formes : « mer. 10 mars · journée », « mer. 10 mars · 9 h–12 h », « 3–14 mars », « 3 mars 13 h – 14 mars ». Un clic sur une puce permet de modifier ou de supprimer.
- La suppression passe par une `AlertDialog`, puis un Toast « Annuler » rétablit l'absence exacte (même id).
- La ligne du professeur résume ses absences : la prochaine et leur nombre (UX-DR13).
- Isolation par établissement (AD-19) : `absence.establishment_id`. L'absence est supprimée en cascade avec son professeur.
- **Chevauchement refusé** (décision de Julien, 2026-12-07) : deux absences du même professeur ne peuvent pas se recouvrir (intervalles semi-ouverts : une absence qui finit à 13 h et une autre qui commence à 13 h ne se recouvrent pas). Refus en 409 `ABSENCE_CHEVAUCHEMENT`, avec l'absence existante dans les paramètres. Une modification ne se compare pas à elle-même. « Annuler » une suppression dont la place a été prise → `ANNULATION_IMPOSSIBLE`.
- **Anonymisation** (décision de Julien) : anonymiser un professeur supprime toutes ses absences (données personnelles datées, RGPD). Les mois déjà générés ne sont pas touchés.
- **Professeur archivé** (décision de Julien) : ses absences restent consultables et modifiables, pour préparer un retour.

**Never:**
- Pas de champ motif ni de type congé / ponctuelle.
- Pas de copie dans les mois (lecture par recoupement en 3.4) ni de bandeau « séances touchées » (epic 7).
- Pas d'absence récurrente : c'est le rôle de la grille (2.5).

## I/O & Edge-Case Matrix

| Scénario | Entrée / état | Résultat | Erreur |
|---|---|---|---|
| Un jour, défaut | 2027-03-10 | `(10, 0) → (10, 1440)`, « mer. 10 mars · journée » | — |
| Un jour, plage | 10 mars, 9 h–12 h | `(10, 540) → (10, 720)` | — |
| Période avec heures | 3 mars, part à 13:00 → 14 mars, revient à 13:00 | `(03, 780) → (14, 780)` | — |
| Deux mois | 25 mars → 5 avril | une seule ligne | — |
| Fin = début | 10 mars, 9 h–9 h | 422 | `ABSENCE_INVALIDE` `{field: end_minute}` |
| Retour avant départ | 14 mars → 3 mars | 422 | `ABSENCE_INVALIDE` `{field: end_date}` |
| Hors pas | pas 1 h, 9 h 30 | 422 | `ABSENCE_INVALIDE` `{field: start_minute, step_minutes: 60}` |
| Passage à 1 h | une absence à 13 h 30 | 409 | `PAS_HORAIRE_INCOMPATIBLE` `{count: 1}` |
| Annuler | absence supprimée | recréée avec le même id | — |
| Chevauchement | 3–14 mars existe ; ajout du 10 mars | 409 | `ABSENCE_CHEVAUCHEMENT` |
| Bord à bord | 10 mars 9 h–13 h existe ; ajout 13 h–17 h | acceptée | — |
| Annuler bloqué | absence supprimée, une autre saisie à la même date | 409 | `ANNULATION_IMPOSSIBLE` |
| Anonymisation | Sophie a 3 absences | 0 absence en base | — |

</frozen-after-approval>

## Code Map

- Domaine : nouveau `server/src/edt/domain/absence.py`, sur le modèle de `domain/unavailability.py`. Il reprend `_whole` (entier strict, `bool` refusé) et le style de `_refuse` (`EstablishmentRuleError(Code.ABSENCE_INVALIDE, {field, step_minutes?})`). Il définit le dataclass `Absence` et `validate_absence(value, step_minutes)`, ainsi que `absences_aligned(absences, step)`. `domain/codes.py` : `ABSENCE_INVALIDE` et `ABSENCE_CHEVAUCHEMENT` (bloc commenté « Story 2.7 »). Le contrôle de chevauchement est une fonction du domaine (`overlaps`) appelée par le service, l'id de l'absence modifiée exclu ; la restauration le refait (conflit → `RestoreConflictError`). Anonymisation : `TeacherService.anonymize` (`application/teachers.py` l.180) supprime les absences du professeur dans la même opération. `domain/ports.py` : `AbsenceRepository` (`list`, `get`, `create`, `update`, `delete`, `restore`) ; restauration sur le modèle de `RoomRepository.delete/restore` (l.175-179).
- Base : `adapters/db/models.py`, `AbsenceRow` à côté de `WeeklyUnavailabilityRow` (l.223). Colonnes `id`, `establishment_id` (FK CASCADE), `teacher_id` (FK `teacher.id` CASCADE, index), `start_date`, `start_minute`, `end_date`, `end_minute`. CHECK aux noms courts : minutes de 0 à 1440, multiples de 30. Migration `0010_absence.py` (révision `0009` → `0010`). `repositories.py` : `SqlAbsenceRepository`, avec une restauration du même id calquée sur `SqlRoomRepository.restore` (l.377-416 : `_lock_for_write`, `sqlite_sequence`, `IntegrityError` → `RestoreConflictError`).
- Application : nouveau `application/absences.py` (`AbsenceService`). Il vérifie que le professeur appartient à l'établissement (sinon `TeacherNotFoundError`) et lit le pas de l'établissement comme `TeacherService.replace_unavailability` (`application/teachers.py` l.122-137). `application/establishments.py` l.193-201 : le comptage du passage à 1 h ajoute les professeurs dont une absence n'est pas alignée (un professeur compte une fois). `TeacherRepository.list` ou le résumé d'onglet doivent exposer « prochaine absence + nombre » pour la ligne.
- Web : nouveau `web/absences.py`, router `/establishments/{establishment_id}/teachers/{teacher_id}/absences`. Routes `GET`, `POST`, `PUT /{absence_id}`, `DELETE /{absence_id}` (204) et `POST /{absence_id}/restore` (204), sur le modèle de `web/rooms.py` l.115-145. Erreurs mappées comme dans `web/teachers.py` (`_rule_error` l.56, `_not_found` l.60), entrées `StrictInt`/`StrictStr`. Branchement dans `web/app.py` (l.89-96, l.173-180). `TeacherResponse` gagne `next_absence` et `absence_count`. Régénérer `app/src/api/schema.d.ts`.
- SPA, dans `app/src/features/establishment/` :
  - nouveau `AbsencesSheet.tsx`, structure de `UnavailabilitySheet.tsx` (l.14 imports `Sheet*` ; pas lu par `useSettings`, l.66) ;
  - nouveau `AbsenceForm.tsx`, réutilisable par la story 3.4 : `<input type="date">` natif comme `HolidaysPanel.tsx` l.155, et `input type="time"` avec `step` = pas × 60 ;
  - nouveau `absences-api.ts`, sur le modèle de `teachers-api.ts` (l.68, `toastRefusal` l.14), qui invalide aussi `teachersQueryKey` ;
  - `TeachersPanel.tsx` : nouvelle colonne d'affichage « Absences » (résumé + bouton) à côté de `UnavailabilityCell` (l.86-100, l.194-200), `Sheet` monté comme à l.290-297 ;
  - `fieldError()` sort de `HolidaysPanel.tsx` (l.33-41) vers `establishment-api.ts` pour être partagé ;
  - `AlertDialog` et `toastUndo` comme dans `CourseTypesPanel.tsx` (l.202, l.283-298).
- `app/src/lib/format.ts` : formats des puces à partir de `formatShortDate` (l.68) et `formatTimeRange` (l.100). `i18n/fr.json` (racine) : clés `app.pages.establishment.teachers.absences.*` et texte du code `codes.ABSENCE_INVALIDE`. `test_codes_catalogue.py` vérifie la présence du texte.
- Tests à révision figée `0009` → `0010` : `tests/test_establishments.py` l.325, `tests/test_backup.py` l.33-40, 112, 115, 159, 174, 211, `tests/test_backup_remote.py` l.169, 176.
- Ne pas changer : `weekly_unavailability` et la grille (2.5), la logique de `aligned` des plages.

## Tasks & Acceptance

**Execution:**
- [x] `server/src/edt/domain/absence.py`, `codes.py`, `ports.py`, `i18n/fr.json` -- validation (ordre, pas), port du dépôt, code -- règles.
- [x] `server/src/edt/adapters/db/models.py`, migration `0010_absence.py`, `repositories.py` -- table, dépôt, restauration même id -- stockage.
- [x] `server/src/edt/application/absences.py`, `establishments.py`, `teachers.py` (anonymisation), `web/absences.py`, `web/teachers.py`, `web/app.py`, `schema.d.ts` -- cas d'usage, compte du passage à 1 h, API, résumé dans la réponse professeur -- service.
- [x] `app/src/features/establishment/AbsencesSheet.tsx`, `AbsenceForm.tsx`, `absences-api.ts`, `TeachersPanel.tsx`, `establishment-api.ts`, `HolidaysPanel.tsx`, `lib/format.ts` -- Sheet, formulaire, puces, résumé de ligne -- interface.
- [x] Tests serveur : une ligne de la matrice par test, colonnes exactes de `absence`, cascade, isolation (établissement et professeur d'un autre établissement), révisions `0010`. Tests SPA : un jour par défaut, plage horaire, période avec « Part à » / « Revient à », erreur sous le champ, refus de chevauchement affiché, bouton « Absences » d'un professeur archivé, à venir / passées repliées, modifier, supprimer puis Annuler, résumé de ligne, `step` des champs d'heure à 1 h.

**Acceptance Criteria:**
- Given la ligne de Sophie, when je clique sur « Absences », then un `Sheet` s'ouvre sans champ motif, avec « + Absence » ; ses absences passées sont repliées.
- Given une absence enregistrée, when je reviens à l'onglet Professeurs, then la ligne de Sophie montre sa prochaine absence et le nombre total.
- Given la CI, when elle tourne, then pytest, import-linter, SPA (lint, typecheck, tests, build), contrat et restauration passent.

## Implementation Notes

- **Domaine** (`domain/absence.py`) : `Absence(start_date, start_minute, end_date, end_minute)` ; `validate_absence(value, step)` valide dans l'ordre `start_date`, `start_minute`, `end_date`, `end_minute` (dates ISO `AAAA-MM-JJ` entre 2000 et 2100 ; minutes entières strictes, `bool` et décimaux refusés). Début dans `[0, 1440 − pas]`, fin dans `[pas, 1440]` : un instant n'a qu'une écriture (pas de `(13, 1440)` = `(14, 0)`), d'où un simple ordre (date, minute). Refus `ABSENCE_INVALIDE {field}` (ordre, date) ou `{field, step_minutes}` (heure). `overlaps`, `overlapping(paires (clé, absence), candidate)`, `absences_aligned`.
- **Stockage** : table `absence` (migration `0010`, `AUTOINCREMENT`), CHECK `ck_absence_minutes_range`, `ck_absence_minutes_step` (multiples de 30), `ck_absence_end_after_start` ; FK CASCADE vers `establishment` et `teacher`, index `ix_absence_teacher_id`. Pas de colonnes d'horodatage (aucun « Annuler » de modification).
- **Application** : `AbsenceService` (lit le pas de l'établissement). Chevauchement contrôlé par `SqlAbsenceRepository.create/update` sous `_lock_for_write` avec `overlapping` (l'absence modifiée exclue) → `AbsenceOverlapError(existing)`, que le service traduit en `AbsenceConflictError` → 409 : deux envois simultanés ne passent pas tous les deux. « Annuler » : `SqlAbsenceRepository.restore` refait le contrôle de chevauchement sous le verrou d'écriture, refuse un id existant ou jamais attribué ; une saisie devenue hors pas → `ANNULATION_IMPOSSIBLE`. Anonymisation : la suppression des absences est faite par `SqlTeacherRepository.anonymize`, dans la même transaction que le changement de nom. `update_settings` compte l'union des professeurs à plage ou absence non alignée. `TeacherService` reçoit `AbsenceRepository` : `NamedTeacher.next_absence` (première absence dont le dernier jour n'est pas passé, date du serveur) et `absence_count` (total, passées comprises).
- **API** : `ABSENCE_CHEVAUCHEMENT` porte `{absence_id, start_date, start_minute, end_date, end_minute}` ; `ANNULATION_IMPOSSIBLE` d'une absence en 409 (matrice), contrairement aux autres ressources (422). `TeacherResponse.next_absence: AbsenceResponse | null`, `absence_count`.
- **SPA** : `AbsenceForm` : « Un jour » a une case « Journée entière » et, décochée, « Heure de début » / « Heure de fin » ; « Une période » a une case par date, décochée au départ → « Part à », au retour → « Revient à ». Un champ d'heure affiché est obligatoire ; `step` = pas × 60. Le refus d'un « Annuler » est affiché par l'`onError` de la mutation `restore` (le `Sheet` peut être fermé avant le clic). Dates : `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` exigé avant `fromisoformat` (`2027-W10-3` refusé) ; `absenceFormError` (dans `absences-api.ts`, pour la règle oxlint `only-export-components`) traduit `ABSENCE_INVALIDE` en message propre au champ et `ABSENCE_CHEVAUCHEMENT` en « Chevauche l'absence « 3–14 mars » … » sous le formulaire. `formatAbsence` et `todayIso` dans `lib/format.ts` ; l'année n'apparaît que pour une période qui change d'année. Les absences passées sont celles dont le dernier jour est avant la date locale du navigateur. `[data-sonner-toaster] { pointer-events: auto }` (`index.css`) et `onInteractOutside` du `Sheet` : le Toast « Annuler » reste cliquable sans fermer le panneau modal.
- `PAS_HORAIRE_INCOMPATIBLE` mentionne désormais les absences.

## Spec Change Log

## Review Triage Log

Revue 1 (2026-12-07, Blind Hunter = BH, Edge Case Hunter = ECH, Verification Gap = VG, relecture de l'orchestrateur = O).

| # | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|
| 1 | O : une seule case « Journée entière » pour une période | medium | Les critères de l'epic et UX-DR21 prévoient une case par date : décocher sur le 3 demande « Part à », sur le 14 « Revient à ». `AbsenceForm.tsx` n'a qu'une case, qui ouvre les deux heures ; un retour laissé vide vaut 24 h. Pour « Un jour », les libellés sont « Part à / Revient à » au lieu de début / fin. Correction locale au composant. | patch |
| 2 | BH, ECH : contrôle de chevauchement hors du verrou d'écriture (création, modification) | medium | `AbsenceService.create/update` lisent les absences puis écrivent dans une autre transaction ; deux envois simultanés (double envoi) passent tous les deux. `restore` le fait déjà sous `_lock_for_write`. | patch |
| 3 | ECH : refus d'« Annuler » perdu si le `Sheet` est fermé avant le clic sur le Toast | medium | `restore.mutate(…, {onError: toastRefusal})` : les rappels propres à l'appel ne partent plus après le démontage du composant. Supprimer, fermer le panneau, puis cliquer « Annuler » est un enchaînement courant. | patch |
| 4 | ECH : `date.fromisoformat` accepte une date ISO semaine de 10 caractères (`2027-W10-3`) | low | Python ≥ 3.11 ; correction directe par une expression régulière `AAAA-MM-JJ`. | patch |
| 5 | VG : aucune absence « en cours » ni « finie hier » testée (résumé de ligne, À venir / Passées) | medium | Tests sur 2001 et 2099 seulement, horloge réelle ; inverser la borne ne casse aucun test. | patch |
| 6 | VG : rafraîchissement du résumé de ligne après une écriture non vérifié | medium | Aucun test n'observe la ligne après création ou suppression. | patch |
| 7 | VG, BH : message « pas » (`errorStep`) et refus d'« Annuler » non testés côté SPA | medium | Seul `errorOrder` est testé ; le refus d'« Annuler » n'a aucun test. | patch |
| 8 | VG : Toast « Annuler » cliquable au-dessus du `Sheet`, vérifié seulement avec `pointerEventsCheck: 0` | medium | jsdom ne lit pas `index.css` ; aucun banc navigateur dans le dépôt. | defer |
| 9 | BH, ECH : « Annuler » peut recréer un id libéré d'un autre professeur ou établissement, ou après anonymisation | low | Même modèle que salles et types de cours (contrôle `sqlite_sequence` seul) ; il faut fabriquer la requête à la main, l'interface n'envoie que l'absence qu'elle vient de supprimer. Le correctif demande une table des suppressions. | rejeté |
| 10 | BH, ECH, VG : « aujourd'hui » du serveur en UTC, celui du navigateur en heure locale | low | carried 2.6 n° 18 : aucun fuseau d'établissement à lire ; décalage autour de minuit seulement. | rejeté |
| 11 | ECH : course entre le comptage du passage à 1 h et l'écriture des réglages | low | carried 2.9 n° 5. | rejeté |
| 12 | ECH : `Sheet` bloqué si l'absence en cours de modification disparaît (supprimée ailleurs) | low | Un seul Responsable planning ; correctif = nouvelle branche d'état. | rejeté |
| 13 | ECH : paramètres de chevauchement mal formés → `RangeError` | false | Le serveur envoie toujours les quatre champs (`_overlap`). | rejeté |
| 14 | ECH : « Revient à 00:00 » envoie `end_minute 0` avec un message de pas | low | Disparaît avec le correctif 1 si l'heure vide n'est plus admise ; sinon cas rare. | rejeté |
| 15 | ECH : `Sheet` d'un archivé fermé si l'on masque la liste des archivés | low | Enchaînement rare, sans perte de données. | rejeté |
| 16 | BH : puces sans année (passées sur plusieurs années) | low | Formats fixés par UX-DR21 ; le contexte (À venir / Passées) suffit en usage courant. | rejeté |
| 17 | BH : liste des professeurs relit toutes les absences ; pas d'index sur `establishment_id` | low | Quelques dizaines de professeurs et d'absences par établissement. | rejeté |
| 18 | BH : champs date sans `min` / `max` | low | Refus serveur affiché sous le champ. | rejeté |
| 19 | BH : statut de la spec et de sprint-status différents | false | Voulu : sprint-status passe en `review` à l'étape 5. | rejeté |
| 20 | BH : ordre des imports (isort) | false | Pas de ruff en CI (carried 2.6 n° 23). | rejeté |
| 21 | BH : « 10 secondes » écrit en dur dans `confirmBody` | low | Égal à `UNDO_DURATION_MS` ; cosmétique. | rejeté |
| 22 | BH : erreur sous le formulaire non reliée par `aria-describedby`, `aria-invalid` qui reste | low | `role="alert"` annonce déjà l'erreur. | rejeté |
| 23 | BH : aucune contrainte en base entre `absence.establishment_id` et le professeur | low | Même modèle que `weekly_unavailability` ; dépôts toujours filtrés. | rejeté |
| 24 | VG : « Annuler » la création d'un professeur supprime en cascade une absence ajoutée entre-temps | low | Il faut ajouter une absence dans les 10 s qui suivent la création. | rejeté |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence après commit du schéma.
