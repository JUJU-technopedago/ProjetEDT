---
title: 'Story 2.10 : Gérer les jours travaillés exceptionnels'
type: 'feature'
created: '2026-12-10'
status: 'done'
baseline_commit: '35c1cb4f1e9adf583640bd471557eef9197c0476'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-6-charger-et-corriger-les-jours-feries.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Certains pays déplacent des jours ouvrés : en Chine (调休), un samedi ou un dimanche est déclaré travaillé pour rattraper un pont. L'onglet Jours fériés n'en sait rien, et la génération (epic 4) n'aurait aucune règle pour ces jours.

**Approach:** Les jours travaillés exceptionnels sont chargés avec les fériés, depuis la même source. python-holidays les donne (`weekend_workdays`) pour CN, HU, BY, LV, VN, UZ, MM, RU, KZ, KG, AZ, TW. Ils s'affichent dans le même tableau, avec un badge « Jour travaillé » et leur origine. On peut les corriger à la main comme les fériés : ajouter, supprimer, rétablir, déplacer, revenir à la source. La règle de génération est fixée ici, pour l'epic 4.

## Boundaries & Constraints

**Always:**
- Un jour du calendrier de l'établissement porte au plus une entrée, férié **ou** jour travaillé. Ajouter ou corriger vers une date déjà prise → `409 DATE_FERIE_OCCUPEE`, comme aujourd'hui.
- Seuls les jours travaillés de l'année demandée sont gardés : la bibliothèque mêle d'autres années.
- Les corrections priment sur la source et survivent à « Recharger » (AD-12). Une seule fonction `effective(année)` renvoie les deux sortes.
- Le formulaire « Ajouter » offre le choix « Jour férié » / « Jour travaillé ». Le nom est obligatoire pour un férié et facultatif pour un jour travaillé : la source n'en donne pas. Un jour travaillé sans nom s'affiche « Jour travaillé ».
- Chaque état combine couleur, icône et libellé (WCAG 2.2 AA). Le résumé de l'onglet compte les deux sortes séparément : « 11 jours fériés et 6 jours travaillés en 2026 ». Sans jour travaillé, le texte reste inchangé.
- **Règle de génération** (décision de Julien, 2026-12-10, option B) : un jour travaillé exceptionnel tombé un jour sans cours habituel (dimanche, ou samedi sans type de cours) n'ajoute aucune séance d'office. Dans « Fériés et rattrapages » (epic 3), il est proposé comme date candidate pour replacer les séances retirées par un férié ; le Responsable décide mois par mois. Un jour travaillé qui a déjà des cours habituels les garde tels quels. Le mois copie à sa création les jours travaillés effectifs de ses dates, comme les fériés (AD-18).
- La France (API) et le Japon (CSV) n'ont pas de jours travaillés : liste vide, sans erreur. Isolation par établissement (AD-19).

**Never:**
- Pas de jour travaillé « à confirmer » ni de « Décaler d'un jour » : les dates publiées sont officielles.
- Pas d'implémentation de la génération ni de la copie dans un mois (epics 3–4) : la story fixe seulement la règle et l'écrit dans les documents de planification.

## I/O & Edge-Case Matrix

| Scénario | Entrée / état | Résultat | Erreur |
|---|---|---|---|
| Chine 2026 | pays CN, charger 2026 | 6 jours travaillés (4/1, 14/2, 28/2, 9/5, 20/9, 10/10), origine source, badge | — |
| Année non publiée | CN 2027 | fériés seuls, aucun jour travaillé | — |
| France | FR 2027 | aucun jour travaillé | — |
| Ajout manuel | « Jour travaillé », 2027-01-30, sans nom | ligne « Jour travaillé », « Ajouté à la main » | — |
| Date prise | jour travaillé sur un férié existant | refusé | `409 DATE_FERIE_OCCUPEE` |
| Suppression | supprimer le 2026-01-04 (source) | ligne grisée « Rétablir » ; gardée après « Recharger » | — |
| Correction | déplacer le 2026-02-14 au 2026-02-15 | « Corrigé », gardée après « Recharger » | — |

</frozen-after-approval>

## Code Map

- `server/src/edt/domain/holidays.py` -- `SourceHoliday` (l.65), `HolidayOverride` (l.88), `EffectiveHoliday` (l.101) : ajouter `kind` (`KIND_HOLIDAY="holiday"`, `KIND_WORKDAY="workday"`, près de l.39). `effective()` (l.175-231) garde une entrée par date et porte le `kind` ; la correction d'une ligne source hérite de son `kind`. `clean_holiday_name` : nom facultatif pour un jour travaillé.
- `server/src/edt/adapters/holidays/python_holidays.py` -- `fetch` (l.114-140) : ajouter `instance.weekend_workdays` filtré `d.year == year`, `kind=workday`, nom vide, `estimated=False`. `france.py` et `japan.py` restent inchangés.
- `adapters/db/models.py` (`HolidayRow` l.325, `HolidayOverrideRow` l.345) + migration `0012_holiday_kind.py` (`0011` → `0012`, `batch_alter_table`) :
  - colonne `kind` TEXT NOT NULL `server_default 'holiday'`, CHECK `IN ('holiday','workday')`, sur `holiday` et `holiday_override` ;
  - `ck_holiday_name_not_empty` et `ck_holiday_override_name_required` deviennent « nom non vide ou `kind = 'workday'` ».
  - `repositories.py` (l.1013-1100) lit et écrit `kind`.
- `server/src/edt/application/holidays.py` -- `add` (`kind`), `_check_free` (l.239) inchangé : toutes sortes confondues. `application/establishments.py` `_holiday_summary` (l.254-268) compte les deux sortes ; `domain/establishment.py` `tab_statuses` (l.206-211) ; nouveau code `ONGLET_JOURS_FERIES_ET_TRAVAILLES_FAIT {count, workdays, year}` dans `domain/codes.py`.
- `server/src/edt/web/holidays.py` -- `HolidayResponse.kind: Literal["holiday","workday"]`, `HolidayAddRequest.kind` (défaut `holiday`), `DeletedHolidayResponse.kind`. Régénérer `app/src/api/schema.d.ts`.
- `app/src/features/establishment/HolidaysPanel.tsx` -- badge « Jour travaillé » dans la colonne Nom (l.465-580), nom vide affiché « Jour travaillé » ; `AddHolidayForm` (l.95-212) : choix de la sorte (le nom devient facultatif pour un jour travaillé) ; « Confirmer » et « Décaler » jamais montrés sur un jour travaillé. `holidays-api.ts` passe `kind`.
- `i18n/fr.json` (bloc `app.pages.establishment.holidays` l.206, codes l.404-410).
- `_bmad-output/planning-artifacts/epics.md` (2.10 l.680 : règle retenue ; story « Fériés et rattrapages » de l'epic 3 : jours travaillés proposés comme dates de rattrapage ; story de génération de l'epic 4 : aucune séance d'office) et `architecture/ARCHITECTURE-SPINE.md` (AD-18 l.236-252 : le mois copie aussi les jours travaillés effectifs) -- consigner la règle (option B).
- Tests : `server/tests/test_holidays.py` (helpers `_regler`, `_annee`, `_ajouter`, `_colonnes` l.437, python-holidays l.366-426), révisions figées `0011` → `0012` (`test_backup.py`, `test_backup_remote.py`, `test_establishments.py`) ; `HolidaysPanel.test.tsx`, `EstablishmentPage.test.tsx` l.92.

## Tasks & Acceptance

**Execution:**
- [x] `domain/holidays.py`, `codes.py`, `establishment.py` -- `kind`, `effective`, nom facultatif, résumé -- règles.
- [x] `adapters/holidays/python_holidays.py`, `models.py`, migration `0012`, `repositories.py` -- jours travaillés chargés et stockés.
- [x] `application/holidays.py`, `application/establishments.py`, `web/holidays.py`, `schema.d.ts` -- exposés et ajoutables.
- [x] `HolidaysPanel.tsx`, `holidays-api.ts`, `i18n/fr.json` -- badge, ajout, résumé.
- [x] `epics.md`, `ARCHITECTURE-SPINE.md` -- règle de génération consignée.
- [x] Tests : une ligne de la matrice par test serveur (CN 2026 et 2027 sur python-holidays figé, France, ajout sans nom, date prise, suppression et correction après « Recharger »), colonnes de la migration, isolation ; SPA : badge, ajout d'un jour travaillé, pas de « Confirmer »/« Décaler », résumé de l'onglet.

**Acceptance Criteria:**
- Given un établissement en Chine, when j'ouvre Jours fériés 2026, then les fériés et les 6 jours travaillés apparaissent triés par date, chaque jour travaillé avec son badge et son origine.
- Given la CI, when elle tourne, then pytest, import-linter, SPA (lint, typecheck, tests, build), contrat et restauration passent.

## Implementation Notes

- **Date prise à l'ajout** (lecture de « comme aujourd'hui ») : `add` refuse en `409 DATE_FERIE_OCCUPEE` seulement si la date porte une entrée de l'**autre** sorte (jour travaillé sur un férié, ou l'inverse), période refusée en entier ; un ajout de même sorte prime toujours sur la source (story 2.6, « Fermeture de Noël » couvre le 25/12). Déplacer ou corriger vers une date prise est refusé, toutes sortes confondues.
- python-holidays : si une date est à la fois fériée et travaillée, le férié l'emporte. Migration `0012` : les CHECK de `0008` portaient un nom doublement préfixé (`ck_holiday_ck_holiday_name_not_empty`), retirés sous ce nom réel.
- Résumé : nouveau code `ONGLET_JOURS_FERIES_ET_TRAVAILLES_FAIT {count, workdays, year}` ; sans jour travaillé, l'ancien code reste. `DATE_FERIE_OCCUPEE` reformulé (« jour férié ou jour travaillé »).
- Documents : règle B dans `epics.md` (2.10, 3.1 copie, 3.6 dates de rattrapage candidates, 4.2 aucune séance d'office) et AD-18.

## Review Triage Log

Revue du 2026-12-10 (blind, edge-case, verification-gap) :

| # | Constat | Verdict | Route |
|---|---|---|---|
| 1 | `_check_same_kind` charge l'année suivante (réseau, erreurs possibles) pour une période à cheval | medium — `_current` appelle `_load(reload=False)` | patch (charge stockée seulement) |
| 2 | « Rétablir » un jour travaillé supprimé sur une date prise entre-temps par un ajout de l'autre sorte : entrée masquée | low — `revert_source` ne vérifie rien ; correctif = appel d'un helper existant | patch |
| 3 | Test du résumé de l'onglet dépendant de `date.today()` (branche faible dès 2027) | gap vérifié | patch (horloge figée) |
| 4 | Confirmer/Décaler un jour travaillé : statuts HTTP non vérifiés | low — `.json()` sans `status_code` | patch |
| 5 | Ajout d'un jour travaillé sur un férié manuel, et de même sorte sur la source : non testés | gap | patch (2 tests) |
| 6 | `findByText` du Toast affaibli en `findAllByText` | maybe-false — doublon possible caché | patch (rétablir ou expliquer) |
| 7 | Ligne d'édition d'un jour travaillé (« Nom (facultatif) ») non testée | gap | patch |
| 8 | Titre « Ajouter un jour férié » et légende « Sorte » | low — texte direct | patch |
| 9 | Docstring de `web/holidays.py` « autre férié » | low — texte direct | patch |
| 10 | `last_updated` de sprint-status au format ISO | low — format `MM-DD-YYYY HH:MM` du fichier | corrigé directement |
| 11 | Adaptateur : « le férié l'emporte » sans test (date à la fois fériée et travaillée) | low — aucune paire réelle connue | defer |
| 12 | Rechargement qui ramène une entrée de l'autre sorte sous un ajout à la main : masquée | false — les corrections priment (AD-12), comme pour une même sorte | rejeté |
| 13 | Ajouts concurrents entre contrôle et écriture | low — même schéma que `_check_free`, un seul compte | rejeté |
| 14 | Correction sans nom d'un jour travaillé devenu férié au rechargement | low — improbable | rejeté |
| 15 | `validate_kind` lève `ValueError` | false — l'API (`Literal`) ne laisse passer que les deux sortes | rejeté |
| 16 | `kind` d'une correction périmé si la source reclasse la date | low — improbable | rejeté |
| 17 | `confirm_source` n'écrit pas la sorte | false — inaccessible (jour travaillé jamais « à confirmer ») | rejeté |
| 18 | `NOM_FERIE_INVALIDE` (« entre 1 et 80 ») pour un jour travaillé de plus de 80 caractères | low — rare | rejeté |
| 19 | Ligne supprimée : badge absent si sans nom, non barré si nommé | low — libellé présent dans les deux cas | rejeté |
| 20 | Tests liés à la version de python-holidays | false — version figée et vérifiée ; échec bruyant à la mise à jour | rejeté |
| 21 | Jour travaillé écarté sans trace par l'adaptateur | false — règle voulue (Implementation Notes) | rejeté |
| 22 | CHECK `kind` de `holiday_override` non testé | low | rejeté |
| 23 | Story `in-progress`, spec non suivie, suivi epic 3 | rejeté — étape 5 ; règle écrite dans `epics.md` | rejeté |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api` puis comparer `app/src/api/schema.d.ts` -- aucune différence.
