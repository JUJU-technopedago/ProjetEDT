---
title: 'Story 3.1 : Créer un mois et ses sessions'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_commit: '0cdaaeb9ad65b4b4f463f6f4f605dce28433612e'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** La page Mois de planification n'est qu'un état vide : on ne peut pas créer de mois, et rien ne fige les valeurs de l'établissement pour un mois donné. Sans cela, ni les groupes (3.2) ni la génération (epic 4) n'ont de support.

**Approach:** Un dialogue « Créer un mois » choisit un mois civil et les types de cours qui s'y déroulent (une session par type coché, avec sa date de début et sa date de fin). La création copie en une transaction les valeurs habituelles dans des tables propres au mois (AD-18). La page d'un mois affiche l'en-tête, le statut calculé par le serveur et les quatre onglets avec leur état ; leur contenu viendra avec les stories 3.2 à 3.6.

## Boundaries & Constraints

**Always:**
- Un mois par `AAAA-MM` et par établissement (`409 MOIS_DEJA_CREE`). Dans le dialogue, les mois existants sont grisés « Déjà créé ».
- « Créer un mois » est désactivé, raison affichée, tant qu'il manque une salle, un type de cours ou un professeur actif. Le serveur refuse aussi (`422 CREATION_MOIS_IMPOSSIBLE {missing}`).
- Session = un type de cours coché, au plus une par type et par mois. Au moins une session est cochée : sinon « Créer » est désactivé, et le serveur refuse avec `422 AUCUNE_SESSION`.
- **Décisions de Julien (2026-12-11) :**
  - **Date de début** (2A) : par défaut, le premier jour du mois dont le jour de semaine figure dans ses horaires. Un férié ne la déplace pas. Elle reste modifiable avec le champ de date de la 2.11, borné au mois : n'importe quel jour est accepté, et les cours commencent au premier jour prévu à partir de cette date.
  - **Date de fin** (1B) : c'est le dernier jour de cours de la fenêtre `[début, début + 7·N − 1]` (N = `session_weeks`). Elle s'affiche en lecture seule. Exemple : lun.–ven., 4 semaines, début lun. 1er mars → fin ven. 26 mars.
  - **Mois proposés** (3A) : du mois précédant le mois courant jusqu'au mois courant + 12. Le mois sélectionné par défaut est le premier non créé à partir du mois prochain.
  - **Session oubliée** (4B) : ajouter ou retirer une session et supprimer un mois en préparation feront l'objet d'une story à part.
- Une session dont la date de début ou la date de fin sort du mois est refusée : `422 SESSION_HORS_MOIS {course_type, end_date}`. Le dialogue l'affiche avant la validation, sur la ligne de la session.
- La copie se fait en une seule transaction :
  - `month_teacher` reçoit les professeurs actifs, avec présence à vrai, niveaux autorisés et préférés, et volume ;
  - `month_unavailability` reçoit leurs indisponibilités récurrentes ;
  - `planning_month` reçoit le seuil ;
  - `month_holiday` reçoit les fériés et jours travaillés effectifs (`effective(année)`) tombés dans le mois (date, nom, sorte) ;
  - chaque session reçoit le nom de son type de cours ainsi que ses jours, heures, durée en semaines et volume.
  - Les professeurs archivés et les absences ne sont pas copiés.
- Si l'année du mois n'a pas de chargement de fériés pour le pays et la zone, la création est refusée (`422 JOURS_FERIES_NON_CHARGES {year}`). Le dialogue propose alors « Charger les jours fériés de 2027 », qui appelle le chargement existant, ou la case « Je saisirai les jours fériés à la main ». Avec cette case, le mois est créé avec les seuls ajouts manuels de l'année, et la confirmation est gardée sur le mois. Le même chemin s'applique si le pays n'est pas réglé, sans le bouton de chargement.
- Le statut est calculé par le serveur, jamais stocké ; ici « En préparation » (pilule `month-status-preparing`). La liste montre chaque mois (« mars 2027 », statut, « 2 sessions »), du plus récent au plus ancien.
- Page `/e/{id}/mois/AAAA-MM?onglet=…` avec l'en-tête (nom du mois, statut, « Générer le planning » désactivé avec sa raison et un lien vers l'onglet à compléter) et les onglets Groupes · Professeurs du mois · Fériés et rattrapages · Planning (`StatusTabs`). « Groupes » est l'onglet par défaut. États en 3.1, renvoyés par le serveur :
  - Groupes : à faire, « 2 sessions », avec la liste des sessions (« Intensif matin · mars 2027 », dates, jours et heures figés) ;
  - Professeurs du mois : terminé, « 12 professeurs » ;
  - Fériés et rattrapages : terminé, « 1 jour férié » ou « Aucun jour férié » ;
  - Planning : à faire, « Pas encore généré ».
  - Raison de « Générer » : « Ajoutez des groupes à chaque session ».
- Isolation par établissement (AD-19) sur toutes les tables et routes. Codes `{code, params}` traduits dans `i18n/fr.json`. WCAG 2.2 AA.

**Never:**
- Pas de reprise des groupes du mois précédent : c'est la 3.2, la case n'apparaît pas encore. Pas de groupes, de professeurs du mois modifiables, d'absences, de séances ni de rattrapages (3.2 à 3.6).
- Pas de génération (epic 4). Pas d'ajout ni de retrait de session après la création, ni de suppression de mois (story à part, décision 4B).
- Aucun chargement réseau implicite à la création. Aucune lecture des tables de l'établissement par la page du mois après sa création.

## I/O & Edge-Case Matrix

| Scénario | Entrée / état | Résultat | Erreur |
|---|---|---|---|
| Nominal | mars 2027, Intensif matin (lun.–ven., 4 sem.) + Cours du soir | début lun. 1er mars, 2 sessions, profs actifs et fériés de mars copiés | — |
| Archivé | 1 prof archivé, 3 actifs | 3 `month_teacher` | — |
| Fin | lun.–ven., 4 sem., début lun. 1er mars | fin ven. 26 mars | — |
| Hors mois | Intensif 4 semaines, début 15 mars | refusé, rien créé | `422 SESSION_HORS_MOIS` |
| Aucune session | aucun type coché | refusé | `422 AUCUNE_SESSION` |
| Doublon | mars 2027 existe | refusé | `409 MOIS_DEJA_CREE` |
| Fériés absents | 2028 jamais chargé, sans case | refusé | `422 JOURS_FERIES_NON_CHARGES` |
| Saisie manuelle | idem + case cochée | créé avec les seuls ajouts manuels de 2028 | — |
| Immuable | volume habituel ou horaires changés après création | le mois garde ses valeurs | — |
| Isolation | mois de l'établissement 2 lu depuis le 1 | introuvable | `404 RESSOURCE_INTROUVABLE` |

</frozen-after-approval>

## Code Map

- `server/src/edt/adapters/db/models.py` -- nouveaux `PlanningMonthRow`, `SessionRow`, `MonthTeacherRow`, `MonthUnavailabilityRow`, `MonthHolidayRow`, sur le modèle de `CourseTypeRow` (l.155), avec `sqlite_autoincrement` et `establishment_id` non nul (FK). Les colonnes et contraintes copiées suivent `teacher` (l.195), `weekly_unavailability` (l.229) et `course_type`.
- `server/src/edt/adapters/db/migrations/versions/0013_planning_month.py` -- `down_revision="0012"`, `op.create_table` comme dans `0010_absence.py`, `downgrade` qui lève `NotImplementedError`. Attention au double préfixe des CHECK (commentaire de la 0012). `tests/test_migrations.py` compare la base aux modèles.
- `server/src/edt/domain/ports.py` -- port `MonthRepository` (`list`, `get(eid, "AAAA-MM")`, `create(snapshot)`), types figés. `domain/months.py` (nouveau) -- fonctions pures : début par défaut, date de fin, contrôle hors mois, statut et états des onglets, raison de « Générer ».
- `server/src/edt/adapters/db/repositories.py` -- `SqlMonthRepository.create`, qui fait toute la copie dans un seul `with self._sf.begin()` + `_lock_for_write` (l.299). Aucun dépôt ne partage de transaction : la lecture des valeurs habituelles et l'écriture doivent se faire dans cette même méthode, ou bien le service passe au dépôt un instantané lu juste avant et la méthode revérifie l'unicité du mois.
- `server/src/edt/application/months.py` (nouveau) -- `MonthService` : prérequis via `count_active` et les comptes de `domain/establishment.py` `tab_statuses`. Fériés : `HolidayRepository.get_load` (sans charger), `list_overrides`, `domain/holidays.py` `effective` (l.205), filtré sur les dates du mois.
- `server/src/edt/web/months.py` (nouveau) -- `APIRouter(prefix="/establishments/{establishment_id}/planning-months")`, dépendance `Active` (`web/establishments.py`) :
  - `GET` (liste + `create_blocked`) ;
  - `POST /preview` (sessions proposées pour un mois et des débuts : fin, erreur ; appelé à chaque changement, comme la cohérence de la 2.3) ;
  - `POST` (création) ;
  - `GET /{month}` (en-tête, sessions, onglets, raison).
  - Câblage dans `web/app.py` `_lifespan` (l.136-200) et dans les routers (l.92-100).
- `server/src/edt/domain/codes.py` + `i18n/fr.json` (section `codes`) -- `MOIS_DEJA_CREE`, `CREATION_MOIS_IMPOSSIBLE`, `AUCUNE_SESSION`, `SESSION_HORS_MOIS`, `JOURS_FERIES_NON_CHARGES`, et les codes des résumés et raisons. `tests/test_codes_catalogue.py` vérifie les deux sens.
- `app/src/features/months/` -- remplacer le placeholder `MonthsPage.tsx`. Ajouter `months-api.ts` sur le modèle de `features/establishment/course-types-api.ts`, ainsi que `CreateMonthDialog.tsx` (`dialog`, `DateField` de `components/date-field.tsx` au format réglé) et `MonthPage.tsx`. Réutiliser `StatusTabs` et l'onglet dans l'URL de `EstablishmentPage.tsx` (`TAB_PARAM='onglet'`). Pilule : jetons `--status-*` de `index.css`, spec `month-status-*` dans `ux-designs/.../DESIGN.md:269`. Ajouter la route `e/:establishmentId/mois/:month` dans `App.tsx`.
- Ne pas modifier les tables et services de l'epic 2, à part une lecture éventuelle ajoutée à un port existant.

## Tasks & Acceptance

**Execution:**
- [x] `models.py` + `0013_planning_month.py` -- les 5 tables :
  - `planning_month(month TEXT 'AAAA-MM', overtime_threshold_pct, manual_holidays)`, unique `(establishment_id, month)` ;
  - `session(planning_month_id, course_type_id` nullable `SET NULL, name, weekdays, start_minute, end_minute, session_weeks, planned_minutes, start_date, end_date)`, unique `(planning_month_id, course_type_id)` ;
  - `month_teacher(planning_month_id, teacher_id, present, allowed_levels, preferred_levels, planned_minutes)` ;
  - `month_unavailability(month_teacher_id, weekday, start_minute, end_minute)` ;
  - `month_holiday(planning_month_id, date, name, kind)`, unique `(planning_month_id, date)`.
  - Suppressions en cascade depuis le mois. Choisir le `ON DELETE` de `teacher_id` en accord avec l'anonymisation de la 2.4.
  -- le socle d'AD-18.
- [x] `domain/months.py`, `ports.py`, `repositories.py`, `application/months.py` -- règles, copie transactionnelle, statut et états des onglets.
- [x] `web/months.py`, `web/app.py`, `codes.py`, `i18n/fr.json`, puis `npm --prefix app run gen:api` -- l'API et le contrat.
- [x] `server/tests/test_months.py` -- la matrice entière, la colonne exacte de chaque table, la transaction (rien n'est écrit en cas de refus), l'isolation de chaque route (`ROUTES`, `deux_etablissements` comme dans `test_course_types.py:474-545`), le domaine (début par défaut ou modifié, fin = dernier jour de cours, mois de 28 à 31 jours, débord).
- [x] `app/src/features/months/*`, `App.tsx` -- liste, dialogue, page du mois, avec les tests vitest (raison du bouton désactivé, mois grisé, fin en lecture seule, erreur hors mois sur la ligne, fériés non chargés, onglet dans l'URL).

**Acceptance Criteria:**
- Given aucune salle, quand j'ouvre Mois de planification, then « Créer un mois » est désactivé et la raison nomme ce qui manque.
- Given le dialogue ouvert sur mars 2027, when je coche un type de cours, then sa date de début et sa date de fin s'affichent ; une session hors mois est signalée sur sa ligne avant la validation.
- Given un mois créé, when je l'ouvre, then l'URL porte le mois et l'onglet, l'en-tête montre « En préparation » et « Générer le planning » est désactivé avec sa raison.

## Implementation Notes

- Choix de l'agent d'implémentation (annoncés) : le nom du professeur n'est pas copié dans le mois (lu dans `teacher`, l'anonymisation s'applique) ; `month_teacher.teacher_id` sans `ON DELETE` (NO ACTION) : « Annuler » la création d'un professeur copié dans un mois est refusé (`ANNULATION_IMPOSSIBLE`). `POST /preview` renvoie aussi `holidays {year, country_set, loaded}`. Type de cours en double dans la requête → `422 REQUETE_INVALIDE`.

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | verification-gap | Aucun test SPA des refus 409/422 du dialogue | medium | `fakeServer` de `months.test.tsx` répond toujours 201 à la création (filé, pré-vérifié) | patch |
| 2 | verification-gap, blind, edge | 404 à la création (type de cours supprimé entre l'aperçu et l'envoi) : aucun message, aperçu non relu | medium | `refusalOf` ne garde que 409/422 ; `toastIfSaveFailed` ne réagit qu'au 5xx/réseau | patch (groupé avec 1) |
| 3 | verification-gap, blind | Branche `except IntegrityError` (course) non testée ; prérequis et professeurs lus hors du verrou (archivé entre-temps copié) | maybe-false (medium si vrai) | `_lock_for_write` sérialise les écritures ; course non démontrée ; un test unitaire du dépôt trancherait | defer |
| 4 | blind | Plage 3A non contrôlée par le serveur | false | 3A porte sur les mois « proposés dans le dialogue » ; l'API seule permet d'autres mois, sans dommage pour l'utilisateur | rejeté |
| 5 | blind, edge | `SESSION_HORS_MOIS` conseille « plus tôt » même pour un début avant le mois | low | atteignable par l'API seule (`DateField` n'émet rien hors bornes, `date-field.tsx:90-94`) ; correction directe du texte | patch |
| 6 | blind, edge | Liste des mois non relue après 409/422 (mois non grisé, bouton toujours actif) | low | `onError` relit seulement l'aperçu ; correction directe | patch |
| 7 | blind | Aucun message quand l'aperçu renvoie `exists: true` | low | `canSubmit` faux sans explication ; atteint avec une liste périmée (autre onglet) | patch |
| 8 | blind | Index manquant sur `session.course_type_id` | low | tables minuscules (quelques sessions par mois) ; coût négligeable | rejeté |
| 9 | blind | CHECK faible sur `planning_month.month`, cohérence `establishment_id` entre tables | false | seul le dépôt écrit, avec un mois validé par `parse_month` et le même `establishment_id` | rejeté |
| 10 | blind | Statut codé en dur dans la liste (`STATUS_PREPARING`) au lieu de `month_status()` | low | divergera de la page du mois quand le statut dépendra de la génération (epic 4) ; correction directe | patch |
| 11 | blind | Jour travaillé sans nom → `IntegrityError` | false | `effective` donne `override.name or ""` et l'adaptateur un nom vide, jamais `None` ; le CHECK accepte `''` pour `workday` | rejeté |
| 12 | blind | « Générer le planning » sans `onClick` | false | toujours désactivé en 3.1 (`generate_blocked()` jamais nul) ; branché par l'epic 4 | rejeté |
| 13 | blind | `GENERATION_GROUPES_MANQUANTS` sans point, ajouté dans le JSX | low | seule entrée du catalogue sans point final ; correction directe | patch |
| 14 | blind | L'aperçu ignore les `starts` incohérents | low | aperçu indicatif ; la création refuse ; aucun utilisateur concerné | rejeté |
| 15 | blind | Bloc « jours fériés non chargés » non annoncé aux lecteurs d'écran | low | apparaît après la réponse, sans `aria-live` ; « Créer » désactivé sans raison annoncée (WCAG) | patch |
| 16 | blind | `schema.d.ts` et la spec absents du diff revu | false | exclusion volontaire (fichier généré, régénéré à l'identique ; spec = claims) | rejeté |
| 17 | edge | Aperçu en échec : « Calcul des sessions… » sans fin, sans erreur | medium | `preview.isError` jamais lu dans `CreateMonthDialog` | patch |
| 18 | edge | Début modifié un jour sans cours enregistré tel quel | false | décision 2A (bloc figé) : n'importe quel jour accepté, les cours commencent au premier jour prévu | rejeté |

## Verification

**Commands:**
- `cd server && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- le contrat est à jour.
