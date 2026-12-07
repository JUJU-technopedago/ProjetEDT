---
title: 'Story 2.11 : Choisir le format de saisie des dates'
type: 'feature'
created: '2026-12-07'
status: 'draft'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-9-regler-le-pas-de-saisie-des-horaires.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Les champs de date (absences, jours fériés) utilisent le champ natif du navigateur, qui suit la langue du navigateur. L'établissement ne peut donc pas imposer la façon dont on tape une date. Or un établissement saisit en JJ/MM/AAAA, un autre en AAAA/MM/JJ.

**Approach:** Un réglage d'établissement « Format de saisie des dates », JJ/MM/AAAA (par défaut) ou AAAA/MM/JJ (`date_input_format`), dans l'onglet Réglages. Un champ de date dédié remplace tous les `<input type="date">`. Il affiche et lit la date dans ce format, et transmet toujours une date ISO au serveur (décision de Julien, 2026-12-07).

## Boundaries & Constraints

**Always:**
- Valeurs permises : `DD/MM/YYYY` ou `YYYY/MM/DD`. Toute autre valeur → 422 `FORMAT_DATE_INVALIDE` (`field: date_input_format`). Les établissements existants passent à `DD/MM/YYYY`.
- **Saisie seulement :** les dates affichées hors des champs (puces, listes, en-têtes) gardent leur forme lisible (« mer. 10 mars »).
- Le champ montre la date dans le format réglé (« 10/03/2027 » ou « 2027/03/10 ») et son libellé d'aide l'indique (« JJ/MM/AAAA »).
- **Champ à segments** (décision de Julien, 2026-12-07) : un seul champ découpé en trois cases jour / mois / année, rangées dans l'ordre du réglage et séparées par « / ». Taper des chiffres remplit la case active, puis passe seul à la suivante quand elle est complète (deux chiffres pour le jour et le mois, ou un chiffre qui ne peut pas en recevoir un second, comme 4 pour le jour ; quatre pour l'année). `↑` / `↓` ajoutent ou retirent 1 à la case active, `←` / `→` changent de case, `Retour arrière` vide la case, `Tab` sort du champ. Une case vide montre « JJ », « MM » ou « AAAA ». Coller une date entière (« 1/3/2027 », « 01-03-2027 », « 2027.03.01 ») la répartit dans les cases selon le format réglé. Chaque case est annoncée aux lecteurs d'écran avec son nom et sa valeur (« jour, 10 »).
- **Bouton calendrier** (décision de Julien) : à droite du champ, il ouvre dans un `Popover` le calendrier du mois de la date saisie (sinon du mois courant). Un clic sur un jour remplit les trois cases et referme le calendrier. Le calendrier est utilisable au clavier.
- Une date mal formée ou inexistante (31/02/2027) est signalée sous le champ, sans envoi au serveur. Le serveur reçoit et renvoie toujours des dates ISO `AAAA-MM-JJ` ; ses règles ne changent pas.
- Les quatre champs de date existants passent au champ dédié : « Un jour » / « Du » / « Au » de l'absence (2.7), ajout d'un jour férié ou d'une période, et correction d'une date fériée (2.6). Les bornes d'année du champ de correction restent appliquées.
- Isolation par établissement (AD-19).

**Never:**
- Pas de changement de l'affichage des dates hors des champs, ni d'autre format (MM/JJ/AAAA…).
- Pas de préférence par compte : le réglage vaut pour tout l'établissement.

## I/O & Edge-Case Matrix

| Scénario | Entrée / état | Résultat | Erreur |
|---|---|---|---|
| Défaut | établissement existant après migration | `date_input_format = DD/MM/YYYY` | — |
| Valeur interdite | `MM/DD/YYYY` | 422, réglage inchangé | `FORMAT_DATE_INVALIDE` |
| Saisie JJ/MM | format `DD/MM/YYYY`, « 10/03/2027 » | envoi `2027-03-10` | — |
| Saisie AAAA/MM | format `YYYY/MM/DD`, « 2027/03/10 » | envoi `2027-03-10` | — |
| Modification | absence du 2027-03-10, format `YYYY/MM/DD` | le champ affiche « 2027/03/10 » | — |
| Date inexistante | « 31/02/2027 » | erreur sous le champ, aucun envoi | message local |
| Collage | format `DD/MM/YYYY`, colle « 1-3-2027 » | cases « 01 / 03 / 2027 », valeur `2027-03-01` | — |
| Collage illisible | colle « mardi » | cases inchangées | — |
| Saut de case | format `DD/MM/YYYY`, tape « 4 » | jour « 04 », curseur sur le mois | — |
| Flèches | jour « 31 », `↑` | jour « 01 » (boucle) | — |
| Incomplet | « 10 / MM / 2027 » à l'envoi | erreur sous le champ, aucun envoi | message local |
| Calendrier | clic sur le 10 mars 2027 | cases remplies dans le format réglé, valeur `2027-03-10` | — |

</frozen-after-approval>

## Code Map

- **Serveur**, sur le modèle exact du pas de saisie (2.9) :
  - `domain/establishment.py` : `DATE_INPUT_FORMATS = ("DD/MM/YYYY", "YYYY/MM/DD")`, `DEFAULT_DATE_INPUT_FORMAT` à côté de `TIME_STEPS` (l.27-28) ; `EstablishmentSettings.date_input_format` ; `validate_settings` refuse avec `FORMAT_DATE_INVALIDE {allowed}` (même style que l.112-116, texte strict).
  - `domain/codes.py` : `FORMAT_DATE_INVALIDE`. `domain/ports.py` : `Establishment.date_input_format`.
  - `adapters/db/models.py` (l.89, l.100) : colonne `date_input_format` TEXT NOT NULL `server_default 'DD/MM/YYYY'`, CHECK `IN (...)` nommée `date_input_format_allowed`. Migration `0011_date_input_format.py` (`0010` → `0011`). `repositories.py` (l.155, 172, 261) : lecture et écriture.
  - `application/establishments.py` (`update_settings`), `web/establishment_settings.py` (l.59 `SettingsResponse`, l.79 `SettingsRequest` requis, l.116 appel) ; `cli.py` si la création d'établissement passe des réglages. Régénérer `app/src/api/schema.d.ts`.
- **SPA** :
  - `SettingsForm.tsx` : `fieldset` « Format de saisie des dates » à deux boutons radio, sur le modèle de « Pas de saisie des horaires » (l.27-34, 65, 168, 200, 300-330) ;
  - nouveau `app/src/components/date-field.tsx` : champ à segments fait maison (pas de bibliothèque de champ de date). Un groupe `role="group"` qui porte le libellé. Trois cases `role="spinbutton"` (`aria-label` « jour » / « mois » / « année », `aria-valuenow`, `aria-valuetext`), `contentEditable` ou `<span tabIndex>` au choix. Props : `value`/`onChange` en ISO (`''` si incomplet ou invalide), `format`, `min`/`max` optionnels, `id` et `aria-*` reçus du formulaire ; erreur locale sous le champ ;
  - calendrier : ajouter le composant `calendar` de shadcn/ui (`app/src/components/ui/calendar.tsx`, dépendance `react-day-picker` figée dans `package-lock.json`), en français, semaine commençant le lundi, dans le `Popover` existant (`components/ui/popover.tsx`) ;
  - fonctions pures (lecture d'un collage, ordre des cases, jours d'un mois, ISO ↔ cases) dans `app/src/lib/format.ts` ou `lib/date-input.ts`, testées unitairement ;
  - remplacer `type="date"` dans `AbsenceForm.tsx` (l.129, « Du » et « Au ») et `HolidaysPanel.tsx` (l.145, 164, 246 ; la correction garde `min`/`max` de l'année). Le format est lu par `useSettings` (déjà utilisé par `AbsencesSheet.tsx` et `HolidaysPanel.tsx` l.303) et passé en prop.
- `i18n/fr.json` : libellés du réglage, aide « JJ/MM/AAAA » / « AAAA/MM/JJ », message de date invalide, texte du code.
- Tests à révision figée `0010` → `0011` : `tests/test_backup.py` (l.33, 40, 86, 112, 115, 159, 174, 211), `tests/test_backup_remote.py` (l.169, 176), `tests/test_establishments.py` (révision figée). Les tests existants qui envoient `PUT …/settings` doivent ajouter le champ (requis), comme pour 2.9.
- Ne pas changer : `formatShortDate`, `formatAbsence` et tout affichage hors champ ; les validations de dates côté serveur.

## Tasks & Acceptance

**Execution:**
- [ ] `server/src/edt/domain/establishment.py`, `codes.py`, `ports.py`, `adapters/db/models.py`, migration `0011`, `repositories.py`, `application/establishments.py`, `web/establishment_settings.py`, `schema.d.ts` -- réglage stocké, validé, exposé -- serveur.
- [ ] `app/src/lib/format.ts`, nouveau champ de date, `SettingsForm.tsx`, `AbsenceForm.tsx`, `AbsencesSheet.tsx`, `HolidaysPanel.tsx`, `i18n/fr.json` -- champ dédié partout, réglage dans Réglages -- interface.
- [ ] Tests serveur : une ligne de la matrice par test côté serveur (défaut, valeur interdite), colonne exacte de la migration, révisions `0011`. Tests SPA : fonctions pures (collage, ordre, jours du mois, ISO), une ligne de la matrice par test pour le champ (frappe avec saut de case, flèches, retour arrière, collage, incomplet, date inexistante, calendrier), modification affichée dans le format, réglage dans Réglages, absence et jour férié saisis dans chaque format.

**Acceptance Criteria:**
- Given le format `YYYY/MM/DD` enregistré dans Réglages, when j'ouvre « + Absence » ou « Ajouter un jour férié », then les champs de date attendent « AAAA/MM/JJ » et une saisie valide est enregistrée.
- Given la CI, when elle tourne, then pytest, import-linter, SPA (lint, typecheck, tests, build), contrat et restauration passent.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api` puis comparer `app/src/api/schema.d.ts` -- aucune différence.
