---
title: 'Story 2.11 : Choisir le format de saisie des dates'
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_commit: '7686e0ad41042dd379f6e95eb6327912fe0c1178'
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
- **Saisie tactile** (décision de Julien, 2026-12-09, après la revue) : sur tablette et téléphone, toucher une case ouvre le clavier numérique virtuel et les chiffres tapés remplissent les cases comme au clavier physique ; le calendrier n'est pas le seul moyen.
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
- [x] `server/src/edt/domain/establishment.py`, `codes.py`, `ports.py`, `adapters/db/models.py`, migration `0011`, `repositories.py`, `application/establishments.py`, `web/establishment_settings.py`, `schema.d.ts` -- réglage stocké, validé, exposé -- serveur.
- [x] `app/src/lib/format.ts`, nouveau champ de date, `SettingsForm.tsx`, `AbsenceForm.tsx`, `AbsencesSheet.tsx`, `HolidaysPanel.tsx`, `i18n/fr.json` -- champ dédié partout, réglage dans Réglages -- interface.
- [x] Tests serveur : une ligne de la matrice par test côté serveur (défaut, valeur interdite), colonne exacte de la migration, révisions `0011`. Tests SPA : fonctions pures (collage, ordre, jours du mois, ISO), une ligne de la matrice par test pour le champ (frappe avec saut de case, flèches, retour arrière, collage, incomplet, date inexistante, calendrier), modification affichée dans le format, réglage dans Réglages, absence et jour férié saisis dans chaque format.

**Acceptance Criteria:**
- Given le format `YYYY/MM/DD` enregistré dans Réglages, when j'ouvre « + Absence » ou « Ajouter un jour férié », then les champs de date attendent « AAAA/MM/JJ » et une saisie valide est enregistrée.
- Given la CI, when elle tourne, then pytest, import-linter, SPA (lint, typecheck, tests, build), contrat et restauration passent.

## Implementation Notes

- **Stockage** : `establishment.date_input_format` TEXT NOT NULL `server_default 'DD/MM/YYYY'`, `CHECK date_input_format IN ('DD/MM/YYYY', 'YYYY/MM/DD')` (`ck_establishment_date_input_format_allowed`), migration `0011` ; révisions figées des tests passées à `0011`.
- **Domaine** : `DATE_INPUT_FORMATS`, `DEFAULT_DATE_INPUT_FORMAT` ; `validate_settings(..., *, time_step_minutes, date_input_format)` (obligatoire, sans défaut) refuse tout ce qui n'est pas exactement l'une des deux chaînes (casse, espaces, non-texte) avec `FORMAT_DATE_INVALIDE {field: date_input_format, allowed}`. `EstablishmentSettings.date_input_format`, `Establishment.date_input_format`.
- **API** : `SettingsRequest.date_input_format` requis (valeur brute, le domaine juge) ; `SettingsResponse.date_input_format: "DD/MM/YYYY" | "YYYY/MM/DD"`. `cli.py` inchangé (la création d'établissement ne passe pas de réglages ; le dépôt écrit le défaut).
- **SPA** : `lib/date-input.ts` (fonctions pures : `segmentOrder`, `daysInMonth`, `segmentsToIso` / `isoToSegments`, `formatInputDate`, `parsePastedDate`, `typeDigit`, `completeSegment`, `stepSegment`, `invalidDateText`). `components/date-field.tsx` : groupe `role="group"` (libellé par `aria-labelledby`), trois `<input inputMode="numeric" role="spinbutton">` contrôlés en tabulation itinérante (une seule case dans l'ordre de `Tab`, puis le bouton calendrier) : au toucher, le clavier numérique virtuel s'ouvre et ses chiffres (événement `input`) sont rejoués comme au clavier physique ; `Entrée` complète la case puis appelle `requestSubmit()` du formulaire ; `aria-invalid` sur le groupe et chaque case ; bouton calendrier nommé « Choisir dans le calendrier » + libellé du champ. Années 1000–9999 seulement ; `↑` / `↓` sur une année incomplète donne l'année courante. Un séparateur (`/`, `-`, `.`, espace) tapé après un chiffre passe à la case suivante. `value` / `onChange` en ISO, `''` si incomplet, inexistant ou hors de `min` / `max`. L'erreur de saisie (date complète inexistante, hors bornes, ou partielle une fois le champ quitté) prime sur `error` reçu du formulaire. Calendrier : `components/ui/calendar.tsx` (shadcn sur `react-day-picker` ^9.14.0, locale `fr`, `weekStartsOn: 1`), dans un `Popover`, `autoFocus` sur le jour choisi.
- **Formulaires** : `AbsenceForm` (prop `dateFormat`), `AddHolidayForm` et `EditRow` (`HolidaysPanel`, format lu par `useSettings`) refusent l'envoi d'une date vide (`invalidDateText`) ; la correction garde `min` / `max` de l'année (date hors année signalée, rien n'est envoyé). Les libellés deviennent des `span` référencés par `aria-labelledby` (un `label for` ne peut viser un groupe). Utilitaire de test `src/test/date-field.ts` (`typeDate`, `dateText`, `dateGroup`).

## Spec Change Log

## Review Triage Log

Revue du 2026-12-09 (blind, edge-case, verification-gap) :

| # | Constat | Verdict | Route |
|---|---|---|---|
| 1 | Cases en `span` : pas de clavier virtuel sur tablette/téléphone, seul le calendrier marche | medium — confirmé (`span role=spinbutton` non éditable) | intent_gap tranché par Julien (saisie tactile exigée, ajoutée à l'intention) ; corrigé par patch ciblé sans tout refaire |
| 2 | Entrée dans une case ne soumet plus le formulaire (le champ natif le faisait) | medium — aucun cas `Enter` dans `handleKeyDown` | patch |
| 3 | ↑/↓ sur une année partielle (« 202 ») donne « 0203 », date valide émise ; années < 100 lues 19xx par `new Date` | medium — `stepSegment` et `segmentsToIso` acceptent l'an 1 | patch (années 1000–9999, année partielle → année courante) |
| 4 | Boutons calendrier tous nommés « Choisir dans le calendrier » (« Du »/« Au » indiscernables) | low — confirmé | patch |
| 5 | `aria-invalid` seulement sur le groupe, pas sur les cases | low — confirmé | patch |
| 6 | Aide du réglage liste « (absences, jours fériés) », fausse dès la 2.10 | low — texte direct | patch |
| 7 | Garde « date manquante » d'« Ajouter un jour férié » non testée | gap vérifié | patch (test) |
| 8 | Garde `end_date` et refus serveur sur une date d'absence non testés | gap vérifié | patch (tests) |
| 9 | Priorité de l'erreur locale sur `error` du formulaire non vérifiée | gap vérifié | patch (assertion) |
| 10 | Bornes du calendrier (jours hors année grisés) non testées | low — gap | patch (test) |
| 11 | Repli `DD/MM/YYYY` dans `HolidaysPanel` pendant le chargement | false — « Ajouter » et la correction exigent `data`, chargé seulement quand les réglages le sont | rejeté |
| 12 | « Au » partiel écrasé quand « Du » se complète ; parent ne peut vider une saisie partielle | low — ordre de saisie improbable, aucun appelant ne remet à vide | rejeté |
| 13 | Champ quitté via le calendrier ouvert : saisie partielle non signalée avant l'envoi | low — signalée à l'envoi de toute façon | rejeté |
| 14 | `format` changé pendant qu'un champ est monté | false — Réglages et formulaires ne sont jamais affichés ensemble | rejeté |
| 15 | Collage illisible sans retour | false — conforme à la matrice (« cases inchangées ») | rejeté |
| 16 | Refus serveur resté affiché après correction de la date (absence) | low — comportement antérieur à la story | rejeté |
| 17 | Formulaire d'absence jamais affiché si les réglages échouent | low — même garde que le pas (2.9), antérieur | rejeté |
| 18 | Message « entre le … et le » avec une seule borne | false — aucun appelant | rejeté |
| 19 | Clic sur le libellé ne place plus le curseur | low — correctif ajoute des gestionnaires partout | rejeté |
| 20 | 422 du réglage : autres champs non vérifiés inchangés | false — couvert par les tests de la 2.1/2.9 | rejeté |
| 21 | Tâche de la spec cite `format.ts` ; statut sprint-status | rejeté — correctif = éditer la spec / étape 5 | rejeté |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api` puis comparer `app/src/api/schema.d.ts` -- aucune différence.
