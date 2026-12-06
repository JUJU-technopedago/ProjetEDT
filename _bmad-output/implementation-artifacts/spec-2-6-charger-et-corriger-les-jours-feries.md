---
title: 'Story 2.6 : Charger et corriger les jours fériés'
type: 'feature'
created: '2026-12-06'
status: 'ready-for-dev'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-5-saisir-les-indisponibilites-recurrentes-sur-une-grille.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** L'onglet Jours fériés est vide : aucune date de fermeture n'est connue, alors qu'un mois ne doit jamais placer de séance un jour férié (FR3, AD-12, UX-DR17).

**Approach:** Charger automatiquement les jours fériés nationaux d'une année, en priorité depuis une source gouvernementale, sinon depuis la bibliothèque python-holidays. Stocker ce chargement une seule fois par (établissement, pays, zone, année), et garder à part les corrections manuelles, qui priment toujours.

## Boundaries & Constraints

**Always:**
- **Sources (décisions de Julien, 2026-12-06, après recherche) :** un adaptateur `HolidaySource` par source, choisi par pays.
  - France : `calendrier.api.gouv.fr/jours-feries/<zone>`.
  - Japon : CSV du Cabinet Office (`https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv`, Shift_JIS), sauf pour une année absente du fichier.
  - Tous les autres pays, et le Japon hors de l'horizon du CSV : **python-holidays** (licence MIT, embarquée dans le serveur, sans réseau), jours nationaux seulement.
  - **Nager.Date n'est plus utilisé** : il exige un sponsoring pour un usage commercial et ne couvre ni le Golfe, ni Israël, la Jordanie, le Liban ou l'Iran.
- Une source gouvernementale injoignable bascule sur python-holidays pour cette année-là. Le bandeau Attention dit alors « Source officielle indisponible (dernière consultation : …). Dates de repli : python-holidays. La saisie manuelle reste possible. ». « Recharger depuis la source » retente la source officielle.
- Les pays proposés dans Réglages sont ceux que python-holidays couvre (liste calculée, le Moyen-Orient compris), et non plus la liste Nager.Date écrite à la main.
- Chargement automatique à la première ouverture d'une année : la source est appelée une seule fois par (établissement, pays, zone, année) et stockée dans `holiday_load`, avec la source et la date de consultation (« Source : calendrier.api.gouv.fr, consulté le 29 novembre 2026 »). Changer de pays ou de zone charge une nouvelle liste.
- **Dates à confirmer (décision de Julien) :** une fête fixée par l'observation de la lune (dates islamiques que python-holidays marque comme estimées) est stockée « à confirmer » et affichée avec ce badge. Sur une telle date :
  - « Confirmer » la valide telle quelle ;
  - « Décaler d'un jour » (la veille ou le lendemain) la déplace et la confirme.
  
  Un bandeau rappelle chaque date à confirmer qui tombe dans les 14 prochains jours : « Aïd el-Fitr (à confirmer) le jeu. 8 avril ».
- **Saisie manuelle (décision de Julien) :**
  - ajouter « Un jour » ou « Une période » (du … au …), avec un nom libre obligatoire (« Fermeture de Noël ») ;
  - supprimer une date de la source ;
  - corriger une date de la source (son nom ou son jour).
  
  Chaque correction est stockée à part, indexée par date, et prime toujours. Origines affichées : « Source officielle » ou « python-holidays », « Ajouté à la main », mention « Corrigé ».
- La liste effective d'une année vient d'une seule fonction `effective(année)`, qui applique les corrections au chargement. « Recharger depuis la source » remplace le chargement et garde les corrections.
- Sélecteur d'année : l'année en cours par défaut, ainsi que la précédente et les deux suivantes.
- Onglet Jours fériés : état « terminé » dès que l'année en cours est chargée, avec le résumé « N jours fériés en 2027 ».
- Adaptateurs testés sur des réponses enregistrées, sans appel réseau en CI ; python-holidays avec une version figée.
- Isolation par établissement (AD-19). Erreurs `{code, params}` avec `field`.

**Never:**
- Pas de régions (Länder, États, provinces) hors des zones françaises : story suivante. Les fêtes locales s'ajoutent à la main.
- Pas de jours travaillés exceptionnels (samedis ou dimanches travaillés en Chine) : story à part, avant l'epic 4.
- Pas de report vers les mois déjà créés : un mois garde sa copie (epic 3) ; décaler un férié dans un mois généré relève des epics 3 et 7.
- Aucun appel réseau pendant la génération, ni ailleurs que lors d'un chargement ou d'un rechargement.

## I/O & Edge-Case Matrix

| Scénario | Entrée / état | Résultat | Erreur |
|---|---|---|---|
| France | FR, `metropole`, 2027, première ouverture | une requête vers l'API ; 11 dates ; « Source : calendrier.api.gouv.fr, consulté le … » | — |
| Deuxième ouverture | même (pays, zone, année) | aucune requête | — |
| Japon | JP, 2027 | dates du CSV, substituts compris | — |
| Japon hors horizon | JP, 2029 (absente du CSV) | python-holidays, origine « python-holidays » | — |
| Repli | AE, 2027 | python-holidays ; Aïd el-Fitr « à confirmer » | — |
| Source injoignable | FR, délai dépassé | dates python-holidays et bandeau Attention ; saisie manuelle possible | — |
| Ajout d'une période | 24/12 → 31/12, « Fermeture de Noël » | 8 dates « Ajouté à la main » | — |
| Nom vide | ajout sans nom | 422 | `NOM_FERIE_INVALIDE`, `field: name` |
| Période inversée | fin avant début | 422 | `PERIODE_FERIE_INVALIDE`, `field: end_date` |
| Supprimer une date source | 14 juillet | absente de `effective` ; « Recharger » ne la rend pas | — |
| Décaler d'un jour | Aïd à confirmer le 8/4 → lendemain | 9/4 confirmé, mention « Corrigé » | — |
| Recharger | après corrections | nouvelle date de consultation ; corrections gardées | — |
| Autre établissement | correction d'une date de B depuis A | 404 | `RESSOURCE_INTROUVABLE` |

</frozen-after-approval>

## Code Map

- `server/src/edt/domain/establishment.py` : `SUPPORTED_COUNTRIES` (liste Nager.Date écrite de mémoire, à remplacer par la liste python-holidays), `FRANCE_HOLIDAY_ZONES`, `tab_statuses` (ajouter l'état de `TAB_HOLIDAYS`), `PAYS_NON_SUPPORTE`. `web/establishment_settings.py` : `GET /api/countries`.
- `server/src/edt/adapters/holidays/` (paquet vide, déjà déclaré dans les contrats import-linter de `pyproject.toml`) : un module par source et un registre pays → source. `httpx` est déjà une dépendance ; ajouter `holidays` (python-holidays) en version figée dans `uv.lock`.
- `server/src/edt/domain/ports.py` : port `HolidaySource` et dépôt. Les règles (`effective`, corrections, dates à confirmer) vont dans un nouveau `domain/holidays.py`.
- `server/src/edt/adapters/db/` : tables `holiday_load` (chargement, source, date de consultation, échec éventuel), `holiday` (dates chargées : date, nom, `estimated`) et `holiday_override` (correction indexée par date : ajout, suppression, correction, confirmation). Migration `0008`. Faire passer les tests à révision figée à `0008`.
- `server/src/edt/application/`, `web/` : nouveau service et routes sous `/api/establishments/{id}/holidays?year=` (lecture avec chargement automatique, rechargement, corrections). Régénérer `schema.d.ts`.
- Tests : réponses enregistrées dans `server/tests/fixtures/holidays/` (JSON France, extrait du CSV Japon en Shift_JIS) ; transport `httpx.MockTransport` ; aucun réseau.
- SPA : `EstablishmentPage.tsx` (l'onglet `jours-feries` est encore un `EmptyState`), nouveau `HolidaysPanel.tsx` et `holidays-api.ts` sur le modèle de `TeachersPanel`/`teachers-api` ; `lib/format.ts` (`formatDate`, jour abrégé) ; `Badge`, `AlertDialog`, `Popover`. Bandeau Attention : jetons d'état de DESIGN.md.
- `i18n/fr.json` : libellés, codes, origines, résumé d'onglet.

## Tasks & Acceptance

**Execution:**
- [ ] `server/src/edt/domain/holidays.py`, `ports.py`, `codes.py`, `establishment.py` : règles, `effective`, liste des pays, état d'onglet ; `i18n/fr.json`.
- [ ] `server/src/edt/adapters/holidays/` : sources France, Japon, python-holidays et registre ; dépendance `holidays` figée.
- [ ] `server/src/edt/adapters/db/` : tables, dépôt, migration `0008`.
- [ ] `server/src/edt/application/holidays.py`, `web/holidays.py`, `web/app.py` ; `schema.d.ts`.
- [ ] `app/src/features/establishment/` : `HolidaysPanel.tsx`, `holidays-api.ts`, `EstablishmentPage.tsx`.
- [ ] Tests serveur : une ligne de la matrice par test, adaptateurs sur réponses enregistrées, isolation, colonnes exactes des trois tables.
- [ ] Tests SPA : chargement et source affichée, ajout d'un jour et d'une période, suppression, correction, « à confirmer » (confirmer, décaler), bandeau de rappel, bandeau de source indisponible, rechargement, sélecteur d'année, onglet au niveau de la page.

**Acceptance Criteria:**
- Given un établissement en France (`metropole`), when j'ouvre l'onglet Jours fériés, then l'année en cours se charge seule, la liste affiche la source et la date de consultation, et l'onglet passe à « terminé ».
- Given les Émirats et un Aïd « à confirmer » dans 10 jours, when j'ouvre l'onglet, then le bandeau de rappel le cite ; when je choisis « Décaler d'un jour › lendemain », then la date est déplacée et confirmée, et le rappel disparaît.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent, sans appel réseau.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
