---
title: 'Story 2.8 : Charger les jours fériés d''une région'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_commit: '3fef3c419c15602a52046e17fea9a58b5abf9a0b'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-6-charger-et-corriger-les-jours-feries.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Hors de France, seuls les jours fériés nationaux se chargent : un établissement en Bavière, en Catalogne ou au Québec doit saisir ses fêtes régionales à la main.

**Approach (version light, décision de Julien, 2026-12-06) :** une liste « Région » dans Réglages, affichée seulement quand python-holidays connaît des régions pour le pays. Au chargement, python-holidays ajoute les jours fériés de la région aux jours nationaux.

## Boundaries & Constraints

**Always:**
- La liste des régions est calculée à partir des subdivisions de python-holidays (DE, ES, US, CA, CH…), jamais écrite à la main. Libellé : nom connu de python-holidays (« Bayern », « Cataluña »…). **Seules les subdivisions nommées par python-holidays sont proposées (décision de Julien, 2026-12-06) :** les villes (Augsburg, Barcelona, São Paulo Capital, Andria…) et les zones de vacances scolaires (Belgique, Pays-Bas) sont retirées ; 35 pays gardent une liste « Région ».
- La région est facultative : sans région, la liste ne contient que les jours nationaux, comme aujourd'hui.
- La région est enregistrée dans le réglage de zone existant (`holiday_zone`) : un changement de région charge une nouvelle liste et repart des corrections de cette région, comme un changement de zone (décision 2.6 : corrections rangées par pays et zone).
- **France inchangée :** ses zones restent celles de `calendrier.api.gouv.fr` ; Alsace-Moselle couvre déjà Vendredi saint et le 26 décembre.
- Erreur `ZONE_INVALIDE` pour une région inconnue du pays (le formulaire la place sous le champ Région).

**Never:**
- Pas de fusion des zones françaises dans ce réglage (point de l'epic retiré par Julien).
- Pas de fêtes municipales ou locales (saisie manuelle), pas d'autres catégories que les jours fériés publics.
- Pas de migration de base.

## I/O & Edge-Case Matrix

| Scénario | Entrée / état | Résultat | Erreur |
|---|---|---|---|
| Région choisie | DE, région `BY`, 2027 | jours nationaux + fêtes de Bavière (6/1 Épiphanie, 27/5 Fête-Dieu, 1/11 Toussaint) | — |
| Sans région | DE, aucune région | jours nationaux seulement | — |
| Changer de région | DE `BY` → `BE` | nouvelle liste (8/3 Journée des femmes à Berlin) ; corrections de `BY` non appliquées | — |
| Pays sans région | AE | pas de liste « Région » dans Réglages | — |
| Région inconnue | DE, `XX` | 422 | `ZONE_INVALIDE` (placé sous le champ Région par le formulaire) |
| France | FR, `alsace-moselle` | inchangé : Vendredi saint et 26/12 inclus | — |

</frozen-after-approval>

## Code Map

- `server/src/edt/adapters/holidays/python_holidays.py` : `supported_countries()` ; ajouter `regions()` → `{pays: [(code, nom)]}` depuis `cls.subdivisions` et `subdivisions_aliases` (premier alias par code), FR exclu. `PythonHolidaysSource.fetch` : `subdiv = holiday_zone` hors de France (aujourd'hui `None`).
- `server/src/edt/domain/establishment.py` : `validate_settings(…, supported_countries)` refuse toute zone hors de France ; recevoir les régions (mapping pays → codes) et accepter `None` ou un code connu du pays.
- `server/src/edt/application/establishments.py` : `EstablishmentService` reçoit déjà `countries` (injectés depuis `web/app.py`) ; y ajouter les régions par pays.
- `server/src/edt/web/establishment_settings.py` : `CountryResponse` gagne `regions: list[{code, name}]` (vide pour la France et les pays sans région) ; `GET /api/countries`.
- `server/src/edt/web/app.py` : câblage des régions comme pour les pays.
- `app/src/features/establishment/SettingsForm.tsx` : champ Zone (France) ; ajouter un champ « Région » (combobox, option « Aucune région ») pour un pays qui a des régions ; `holiday_zone` envoyé = zone (FR), région ou `null`. Changer de pays remet la région à vide.
- `app/src/features/establishment/establishment-api.ts` : type `Country`. Régénérer `app/src/api/schema.d.ts`.
- `i18n/fr.json` : libellés « Région », « Aucune région », placeholder ; texte de `ZONE_INVALIDE` à élargir (« zone ou région inconnue »).
- Tests : `server/tests/test_establishment_settings.py`, `test_holidays.py` (python-holidays sans réseau) ; `app/src/features/establishment/*.test.tsx`.

## Tasks & Acceptance

**Execution:**
- [x] `server/src/edt/adapters/holidays/python_holidays.py` -- `regions()` et `subdiv` hors de France -- source des régions et du chargement.
- [x] `server/src/edt/domain/establishment.py`, `application/establishments.py`, `web/establishment_settings.py`, `web/app.py` -- validation et liste des régions dans `GET /api/countries` -- réglage enregistré et contrôlé.
- [x] `app/src/features/establishment/SettingsForm.tsx`, `establishment-api.ts`, `i18n/fr.json`, `schema.d.ts` -- champ « Région » -- choix dans Réglages.
- [x] Tests serveur et SPA -- une ligne de la matrice par test ; champ Région affiché ou non selon le pays ; région remise à vide au changement de pays.

**Acceptance Criteria:**
- Given un établissement en Allemagne, when je choisis « Bayern » dans Réglages puis ouvre Jours fériés, then la liste contient les jours nationaux et ceux de Bavière, avec l'origine « python-holidays ».
- Given la CI, when elle tourne, then pytest, import-linter, SPA et contrat passent, sans appel réseau.

## Implementation Notes

- **Régions** : `python_holidays.regions()` (mis en cache par processus) ne garde que les subdivisions ayant un alias, nom = premier alias ; FR exclue, pays sans région nommée absent → 35 pays (BE et NL sans liste). Injectées dans `EstablishmentService(regions=…)` depuis `web/app.py` et `cli.py` ; `validate_settings(…, regions)` accepte hors de France `None` ou un code de la liste, sinon `ZONE_INVALIDE` (ville comme `Augsburg` comprise). `PythonHolidaysSource.fetch` passe `subdiv = holiday_zone` hors de France. `GET /api/countries` : `regions: [{code, name}]` (`RegionResponse`). Aucune migration : stockage et corrections déjà rangés par (pays, zone).
- **SPA** : `SettingsForm.tsx`, combobox « Région » pour un pays qui a des régions, « Aucune région » en tête (valeur sentinelle envoyée `null`), régions triées par nom ; changer de pays vide la zone ou la région, sauf retour au pays enregistré (sa valeur revient). `ZONE_INVALIDE` s'affiche sous le champ visible (Zone ou Région).

## Spec Change Log

- **Implémentation (2026-12-06)** — constat de l'agent : python-holidays mêle aux régions des villes et des zones scolaires, toutes sans nom (alias). Julien décide de ne garder que les subdivisions nommées ; section figée amendée. KEEP : tout le reste de l'implémentation.

## Review Triage Log

Revue 1 (2026-12-06, Blind Hunter = BH, Edge Case Hunter = ECH, Verification Gap = VG).

| # | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|
| 1 | ECH : le libellé de la région indienne `TS` est « TG » (premier alias = un code) | low | Aliases de `TS` : `TG`, `Telangana`… ; seul cas dans les 35 pays (Uri, Zug, Goa, Sal, Haa, Yap, Nui sont de vrais noms). Correction directe : ignorer un alias qui est un code. | patch |
| 2 | VG : revenir au pays enregistré doit rendre sa zone ou région : non testé | medium | Vérifié par VG ; remplacer `saved.zone` par `null` ne casse aucun test. | patch |
| 3 | BH, ECH : `useMemo` de `regionOptions` sans `t` dans ses dépendances | false | `t` est importé de `@/i18n` (portée du module) : le linter refuse de l'ajouter (« Outer scope values aren't valid dependencies »). | rejeté |
| 4 | BH : clé `regionPlaceholder` jamais affichée | low | La valeur vaut toujours `NO_REGION` ou un code ; suppression directe. | patch |
| 5 | BH : la Belgique perd ses fêtes de communauté (11/7, 27/9, 15/11) | false | python-holidays 0.109, catégorie publique : `Flemish`, `French`, `German` n'ajoutent aucun jour en 2027. | rejeté |
| 6 | BH, ECH : région enregistrée disparue après une montée de version de python-holidays | low | Version figée (`holidays==0.109`) ; une montée de version est un choix revu. | rejeté |
| 7 | ECH : liste des pays sans régions (ancien serveur) → région effacée à l'enregistrement | false | La SPA et l'API sont livrées ensemble. | rejeté |
| 8 | BH : `ZONE_INVALIDE` sous un champ caché, message inadapté pour un pays sans région | false | Pour un pays sans région, la SPA envoie `null` : refus inaccessible depuis l'interface. | rejeté |
| 9 | BH : paramètre `regions` facultatif, oubli de câblage silencieux | low | Câblage couvert par les tests HTTP de `/api/countries` et des Réglages. | rejeté |
| 10 | BH : liste des régions construite au démarrage, aussi pour la CLI | low | Environ 0,5 s une fois par processus. | rejeté |
| 11 | BH : noms dans la langue du pays (« British Columbia »), provinces italiennes sous « Région » | low | Conforme à la spec (nom connu de python-holidays) ; aucun alias n'indique sa langue. | rejeté |
| 12 | BH : tests liés à la version 0.109 (35 pays, ordre) | low | Version figée ; une montée de version revoit ces tests. | rejeté |
| 13 | BH : changer de région sans avertissement sur les corrections | low | Même comportement qu'un changement de zone (décision 2.6). | rejeté |
| 14 | BH : la région n'est rappelée que dans Réglages | low | Non demandé ; le choix reste visible dans Réglages. | rejeté |
| 15 | BH : une future source officielle recevrait le code de région | false | Seules FR et JP ont une source officielle ; JP n'a pas de région et FR garde ses zones. | rejeté |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
