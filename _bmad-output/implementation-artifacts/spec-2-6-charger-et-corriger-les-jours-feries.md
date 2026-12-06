---
title: 'Story 2.6 : Charger et corriger les jours fériés'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_commit: 'a567c2dc0d79c6e732f57349eb1aa8d9fed7de20'
route: 'dispatch'
review_loop_iteration: 1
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
  - Japon : CSV du Cabinet Office (`https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv`, Shift_JIS), sauf pour une année absente du fichier. **Noms (décision de Julien, revue 1) :** le CSV ne donne que des noms japonais ; chaque date prend le nom anglais que python-holidays donne au même jour, ou garde son nom japonais si python-holidays n'a pas ce jour.
  - Tous les autres pays, et le Japon hors de l'horizon du CSV : **python-holidays** (licence MIT, embarquée dans le serveur, sans réseau), jours nationaux seulement.
  - **Nager.Date n'est plus utilisé** : il exige un sponsoring pour un usage commercial et ne couvre ni le Golfe, ni Israël, la Jordanie, le Liban ou l'Iran.
- Une source gouvernementale injoignable bascule sur python-holidays pour cette année-là. Le bandeau Attention dit alors « Source officielle indisponible (dernière consultation : …). Dates de repli : python-holidays. La saisie manuelle reste possible. ». « Recharger depuis la source » retente la source officielle.
- Les pays proposés dans Réglages sont ceux que python-holidays couvre (liste calculée, le Moyen-Orient compris), et non plus la liste Nager.Date écrite à la main.
- Chargement automatique à la première ouverture d'une année : la source est appelée une seule fois par (établissement, pays, zone, année) et stockée dans `holiday_load`, avec la source et la date de consultation (« Source : calendrier.api.gouv.fr, consulté le 29 novembre 2026 »). Changer de pays ou de zone charge une nouvelle liste.
- **Dates à confirmer (décision de Julien) :** une fête fixée par l'observation de la lune (dates islamiques que python-holidays marque comme estimées) est stockée « à confirmer » et affichée avec ce badge. Sur une telle date :
  - « Confirmer » la valide telle quelle ;
  - « Décaler d'un jour » (la veille ou le lendemain) la déplace et la confirme. **Fête de plusieurs jours (décision de Julien, revue 1) :** le décalage porte sur tout le bloc de dates « à confirmer » consécutives qui contient la date choisie (Aïd el-Fitr du 9 au 11/3 → du 10 au 12/3) ; toutes sont déplacées et confirmées ensemble.
  
  Un bandeau rappelle chaque date à confirmer qui tombe dans les 14 prochains jours : « Aïd el-Fitr (à confirmer) le jeu. 8 avril ».
- **Saisie manuelle (décision de Julien) :**
  - ajouter « Un jour » ou « Une période » (du … au …), avec un nom libre obligatoire (« Fermeture de Noël ») ;
  - supprimer une date de la source ;
  - corriger une date de la source (son nom ou son jour).
  
  Chaque correction est stockée à part, indexée par date, et prime toujours. Origines affichées : « Source officielle » ou « python-holidays », « Ajouté à la main », mention « Corrigé ».
  - **Corrections par pays et zone (décision de Julien, revue 1) :** chaque correction est rangée sous le pays et la zone de l'établissement. Changer de pays ou de zone repart d'une liste sans correction ; revenir au pays d'avant retrouve les siennes.
  - **Rétablir (décision de Julien, revue 1) :** une date de la source supprimée reste visible, en ligne grisée « Supprimé », avec « Rétablir » ; une date corrigée propose « Revenir à la source ». Les deux retirent la correction : la date de la source réapparaît telle qu'elle a été chargée.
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
| Décaler un bloc | AE 2027, Aïd el-Fitr 9-11/3 à confirmer, lendemain sur le 9/3 | 10, 11 et 12/3 confirmés, mention « Corrigé » | — |
| Rétablir | 14 juillet supprimé, puis « Rétablir » | 14 juillet de nouveau dans `effective`, origine source | — |
| Changer de pays | 1/1 supprimé en FR, passage au JP | 1/1 présent au JP ; retour en FR : 1/1 de nouveau supprimé | — |
| Noms Japon | JP, 2027, CSV | « New Year's Day » le 1/1 (nom anglais python-holidays) | — |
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
- [x] `server/src/edt/domain/holidays.py`, `ports.py`, `codes.py`, `establishment.py` : règles, `effective`, liste des pays, état d'onglet ; `i18n/fr.json`.
- [x] `server/src/edt/adapters/holidays/` : sources France, Japon, python-holidays et registre ; dépendance `holidays` figée.
- [x] `server/src/edt/adapters/db/` : tables, dépôt, migration `0008`.
- [x] `server/src/edt/application/holidays.py`, `web/holidays.py`, `web/app.py` ; `schema.d.ts`.
- [x] `app/src/features/establishment/` : `HolidaysPanel.tsx`, `holidays-api.ts`, `EstablishmentPage.tsx`.
- [x] Tests serveur : une ligne de la matrice par test, adaptateurs sur réponses enregistrées, isolation, colonnes exactes des trois tables.
- [x] Tests SPA : chargement et source affichée, ajout d'un jour et d'une période, suppression, correction, « à confirmer » (confirmer, décaler), bandeau de rappel, bandeau de source indisponible, rechargement, sélecteur d'année, onglet au niveau de la page.

- [x] Revue 1 : bloc décalé ensemble (`/shift`), corrections par pays et zone (`0008` modifiée), « Rétablir » / « Revenir à la source » (`/override`, `deleted`), noms anglais pour le Japon, correctifs et tests du Spec Change Log ; tests serveur et SPA des 4 nouvelles lignes de la matrice.

**Acceptance Criteria:**
- Given un établissement en France (`metropole`), when j'ouvre l'onglet Jours fériés, then l'année en cours se charge seule, la liste affiche la source et la date de consultation, et l'onglet passe à « terminé ».
- Given les Émirats et un Aïd « à confirmer » dans 10 jours, when j'ouvre l'onglet, then le bandeau de rappel le cite ; when je choisis « Décaler d'un jour › lendemain », then la date est déplacée et confirmée, et le rappel disparaît.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent, sans appel réseau.

## Implementation Notes

- **Domaine** (`domain/holidays.py`) : `SourceHoliday` (date, nom, `estimated`), `HolidayLoad`, `HolidayOverride`, `EffectiveHoliday` (`key` = date d'origine, `origin` `source|manual`, `corrected`, `to_confirm`). `effective(year, load, overrides)` : seule fonction de la liste effective ; à une même date, ajout à la main > date corrigée > date de la source ; une correction dont la date d'origine n'est plus dans le chargement est ignorée. `reminders(today, …)` : dates à confirmer des 14 prochains jours. Validations : `NOM_FERIE_INVALIDE` (`field: name`, 1–80 caractères), `PERIODE_FERIE_INVALIDE` (`field: end_date`, fin avant début ou plus de 366 jours), `DATE_FERIE_INVALIDE` (`field: date`, jour corrigé hors de l'année d'origine), `ANNEE_INVALIDE` (`field: year`, 2000–2100). Nouveaux codes de conflit (409) : `PAYS_NON_REGLE`, `DATE_FERIE_OCCUPEE` (déplacer sur un jour déjà férié). Résumé d'onglet `ONGLET_JOURS_FERIES_FAIT` `{count, year}`.
- **Pays** : `SUPPORTED_COUNTRIES` quitte le domaine ; la liste est calculée par `adapters/holidays/python_holidays.supported_countries()` (250 codes, Moyen-Orient compris) et injectée dans `EstablishmentService` (`validate_settings(…, supported_countries)`, `GET /api/countries`).
- **Japon, noms** : `JapanCabinetOfficeSource` reçoit un fournisseur de noms (python-holidays JP, `language="en_US"`, même année) et remplace le nom du CSV par celui du même jour quand il existe.
- **Sources** (`adapters/holidays/`) : `FranceGovernmentSource` (`/jours-feries/<zone>/<année>.json`), `JapanCabinetOfficeSource` (CSV `cp932` ; année absente = `HolidayYearNotCoveredError`, repli sans échec), `PythonHolidaysSource` (catégorie publique, sans subdivision sauf les zones françaises en repli : `alsace-moselle` → `6AE`, DOM-TOM ; noms en français si proposé, sinon en anglais ; libellé « (estimated) » retiré et date marquée `estimated`, seulement si toutes les fêtes du jour le sont), `registry.build_sources(transport)` (client `httpx` partagé, délai 10 s). `holidays==0.109` figée, `httpx` passe en dépendance d'exécution. Contrat import-linter « python-holidays seulement dans adapters.holidays ».
- **Stockage** (migration `0008`) : `holiday_load (id, establishment_id, country_code, holiday_zone, year, source, consulted_at, failed_source)`, unique par (établissement, pays, zone, année) ; `holiday_zone = ""` hors de la France. `holiday (id, establishment_id, load_id, date, name, estimated)`, supprimée avec son chargement. `holiday_override (id, establishment_id, country_code, holiday_zone, date, manual, action, name, new_date)`, unique par (établissement, pays, zone, `manual`, date) : les ajouts à la main et les corrections de la source ont deux espaces de clés distincts. Les corrections sont lues et écrites pour le pays et la zone actuels de l'établissement (`holiday_zone = ""` hors de la France). La migration `0008` n'est pas encore commitée : la modifier en place.
- **Service** (`application/holidays.py`) : chargement à la première ouverture (`get_load`, sinon source puis `save_load(replace=False)`, qui garde un chargement concurrent) ; `reload` remplace le chargement (`replace=True`) et retente la source officielle. Source injoignable : repli python-holidays, `failed_source` = nom de la source officielle, journalisé. Les rappels ne lisent que des années déjà chargées. L'état de l'onglet (`EstablishmentService.tabs`) lit le chargement de l'année en cours sans rien charger.
- **API** : `GET|POST reload ?year=`, `POST /manual`, `PUT|DELETE /manual/{day}`, `PUT|DELETE /source/{day}`, `POST /source/{day}/confirm` ; toutes renvoient `HolidayYearResponse` (`load.official`, `holidays`, `reminders`). « Décaler d'un jour » = `POST /source/{day}/shift` `{days: -1|1}` : le service trouve le bloc de dates source « à confirmer » consécutives contenant `day` (dans la liste effective), écrit une correction `correct` (nom inchangé, `new_date` ± 1) pour chacune, en une seule écriture ; `_check_free` ignore les membres du bloc ; un bloc qui sort de l'année → `DATE_FERIE_INVALIDE`. `DELETE /source/{day}/override` (« Rétablir » ou « Revenir à la source ») retire la correction source de `day` (404 sans correction). `HolidayYearResponse` gagne `deleted` (dates source supprimées de l'année : `key`, `name`, `date`), calculé par une fonction du domaine à côté de `effective` ; `effective` et le compte de l'onglet ne les comptent pas. `create_app(…, holiday_transport=)` remplace le réseau ; la fixture `holiday_transport` de `conftest.py` refuse toute requête par défaut.
- **SPA** : `HolidaysPanel.tsx` (sélecteur d'année natif, ligne « Source : …, consulté le … », bandeaux Attention `status-warning` pour les rappels et la source indisponible, tableau avec origine, badge « À confirmer », boutons « Confirmer » et « Décaler d'un jour › La veille | Le lendemain », menu de ligne « Corriger/Modifier » (édition en ligne) et « Supprimer » (`AlertDialog`), `Popover` « Ajouter un jour férié »). `holidays-api.ts` (`useHolidays` relit les onglets après chargement ; mutations posant la liste renvoyée dans le cache). Ligne grisée « Supprimé » avec bouton « Rétablir », et « Revenir à la source » dans le menu d'une date corrigée. `formatShortDate` (« jeu. 8 avril ») et `formatDayMonthYear` (« 29 novembre 2026 ») dans `lib/format.ts`. Réponses enregistrées réelles (2026-12-06) dans `server/tests/fixtures/holidays/`, marquées `binary` dans `.gitattributes` (octets Shift_JIS et CRLF préservés).

## Spec Change Log

- **Revue 1 (2026-12-06)** — déclencheurs : constats 1, 2, 3 et 12 du Review Triage Log (intent_gap), tranchés par Julien. Amendé : section figée (bloc décalé ensemble, corrections par pays et zone, Rétablir / Revenir à la source, noms anglais pour le Japon), matrice (4 lignes), Implementation Notes (Stockage, API, SPA, Japon). État évité : refus `DATE_FERIE_OCCUPEE` sur l'Aïd des Émirats ; corrections d'un pays appliquées à un autre ; suppression irréversible ; noms japonais dans l'interface française. **Le code non commité n'est pas annulé** : l'implémentation reprend le code existant. KEEP : tout le reste (sources, repli, `effective`, priorités, dates à confirmer, rappels, onglet, tests existants, réponses enregistrées). Correctifs retenus à appliquer aussi (constats 4 à 11) :
  - `validate_year(key.year)` avant tout chargement dans les routes de correction (hors bornes → 422 `ANNEE_INVALIDE`, sans appel à la source) ;
  - « Corriger » ou décaler une date source dont le nom renvoyé est identique au nom chargé ne lui applique pas la limite de 80 caractères ;
  - les mutations SPA invalident aussi les autres années en cache (préfixe `holidays`) ;
  - tests : « (observed, estimated) » (AL 2027-05-17) et jour mixte (IN 2027-08-15) ; SPA Modifier/Supprimer un ajout à la main (`/manual/`) ; déplacer un ajout à la main sur un jour férié → 409 ; compte de l'onglet après correction ; correction sans changement → pas de correction stockée.

## Review Triage Log

Revue 1 (2026-12-06, Blind Hunter = BH, Edge Case Hunter = ECH, Verification Gap = VG).

| # | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|
| 1 | ECH : « Décaler d'un jour » sur une fête de plusieurs jours (Aïd el-Fitr AE 9-11/3/2027) | high | Le lendemain du 9/3 est « Eid al-Fitr Holiday » (estimé) : `_check_free` → 409 `DATE_FERIE_OCCUPEE`. Le scénario du critère d'acceptation échoue sur un vrai pays du Golfe. | intent_gap |
| 2 | BH, ECH : les corrections ne sont pas liées au pays ou à la zone | medium | `holiday_override` n'a que (établissement, date). Une suppression du 1/1 faite en France reste après un passage au Japon. Choix noté dans les Implementation Notes, mais pas dans l'intention. | intent_gap |
| 3 | BH : une date de la source supprimée ou corrigée ne peut pas être rétablie | medium | Aucune route ne retire une correction `delete`/`correct`, et « Recharger » la garde. Seul recours : un ajout à la main, qui perd l'origine source. | intent_gap |
| 4 | BH, ECH : date hors 2000-2100 dans le chemin des routes de correction | medium | `_find`/`_source_original` chargent `key.year` sans `validate_year` → appel à la source puis échec de la contrainte CHECK → 500. | patch |
| 5 | BH, ECH : « Décaler » ou « Corriger » échoue si le nom source dépasse 80 caractères | medium | `clean_holiday_name` (80) est appliqué au nom renvoyé tel quel ; noms python-holidays jusqu'à 106 caractères (CD 2027). | patch |
| 6 | BH, ECH : cache SPA mis à jour pour la seule année renvoyée | low | Une période du 20/12 au 5/1 laisse l'année suivante (et ses rappels) périmée dans le cache. Correctif direct : invalider le préfixe `holidays`. | patch |
| 7 | VG : la règle « (observed, estimated) » et les jours mixtes ne sont pas testés | medium | Vérifié par VG : AL 2027-05-17, IN 2027-08-15. | patch |
| 8 | VG : aucun test SPA sur Modifier ou Supprimer un ajout à la main (`/manual/`) | medium | Vérifié par VG. | patch |
| 9 | VG : déplacer un ajout à la main sur un jour déjà férié n'est pas testé | medium | Vérifié par VG. | patch |
| 10 | VG : le compte de l'onglet n'est pas testé avec des corrections | medium | Vérifié par VG. | patch |
| 11 | VG : une correction sans changement n'est pas testée | low | Vérifié par VG ; test court. | patch |
| 12 | BH : noms japonais (元日…) issus du CSV dans une interface en français | low | Le CSV du Cabinet Office ne contient que des noms japonais ; python-holidays propose `en_US` pour JP. | intent_gap |
| 13 | BH, ECH : une erreur page 404 de l'API France (année non publiée) est affichée « source indisponible » | low | Le sélecteur ne propose que N-1 à N+2, que l'API couvre (±20 ans). Inaccessible depuis l'interface ; correctif = nouvelle branche. | rejeté |
| 14 | BH : les zones françaises non mappées retombent sur la métropole | false | `set(FRANCE_HOLIDAY_ZONES) == set(FRANCE_SUBDIVISIONS)` vaut `True`. | rejeté |
| 15 | BH, VG : les exceptions de python-holidays ne sont pas interceptées | false | VG a appelé le repli pour les 250 pays, en 2026 et 2027, sans aucune erreur ; la version est figée. | rejeté |
| 16 | BH : un pays sans `fr` ni `en_US` donnerait des noms locaux | false | Tout pays qui déclare des langues propose `fr` ou `en_US` (vérifié sur les 250). | rejeté |
| 17 | BH : un rechargement qui déplace une date estimée rend sa correction orpheline | low | Version python-holidays figée : un rechargement rend les mêmes dates. | rejeté |
| 18 | BH : « aujourd'hui » et l'année en cours pris en UTC | low | Décalage d'un jour autour de minuit seulement ; il n'existe aucun fuseau d'établissement à lire. | rejeté |
| 19 | BH : « dernière consultation » = la tentative échouée | false | Lecture conforme au texte figé : c'est la dernière consultation, réussie ou non. | rejeté |
| 20 | BH : la source officielle n'est jamais retentée automatiquement | false | Voulu : seul « Recharger » retente (intention : aucun appel réseau ailleurs). | rejeté |
| 21 | BH, ECH : un ajout à la main masque une date de la source au même jour | false | Priorité ajout > corrigé > source prévue par la spec ; supprimer l'ajout rend la date. | rejeté |
| 22 | BH : les rappels ne proposent pas d'action ; décaler le 31/12 est refusé | low | Le refus hors de l'année est voulu (`DATE_FERIE_INVALIDE`) ; actions sur les rappels non demandées. | rejeté |
| 23 | BH : placement des imports dans `test_establishment_settings.py` | low | Cosmétique, sans effet (pas de ruff en CI). | rejeté |
| 24 | BH : `holiday.establishment_id` en double sans clé composite | low | Tout accès filtre par établissement et chargement ; aucun appelant divergent nommé. | rejeté |
| 25 | ECH : une route de correction sur une année jamais ouverte charge la source | low | L'interface ouvre toujours l'année avant d'en corriger une date. | rejeté |
| 26 | ECH : deux déplacements concurrents vers le même jour | low | Course entre deux utilisateurs simultanés, improbable ; le correctif touche les transactions. | rejeté |
| 27 | ECH : python-holidays vide (UA, LK en 2027) → « 0 jours fériés » sans avertissement | low | Visible dans le résumé et la liste ; la saisie manuelle reste possible. | rejeté |
| 28 | ECH : une ligne illisible du CSV japonais fait tomber tout le fichier | low | Fichier gouvernemental régulier ; dans ce cas, repli python-holidays. | rejeté |
| 29 | ECH : `observed_label` sans un seul `%s` → `TypeError` | false | Version figée : le repli passe sur les 250 pays (VG). | rejeté |
| 30 | ECH : Réglages en erreur → « Chargement… » sans fin | low | Requête Réglages déjà chargée par la page ; correctif = nouvelle branche. | rejeté |

Revue 2 (2026-12-06, après la boucle n° 1).

| # | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|
| 31 | BH : « Décaler » s'applique aussi à une date non « à confirmer » ; un double clic décale de deux jours | medium | `to_confirm_block` rend `[found]` pour une date confirmée et `shift_source` la déplace depuis sa date actuelle ; la deuxième requête d'un double envoi la décale encore. | patch |
| 32 | BH, ECH : le formulaire d'ajout ignore les refus autres que 422 et 409 | low | `AddHolidayForm.onError` ne traite que `fieldError` ; `EditRow` se rabat sur `toastRefusal`. Correction directe. | patch |
| 33 | BH : « Une période » : « Au » reste au 1/1 quand « Du » change → période inversée au premier envoi | low | `end` initialisé à `${year}-01-01` et jamais aligné sur `start`. Correction directe. | patch |
| 34 | VG : rappel d'une date de janvier de l'année suivante, fin décembre, non testé | medium | Vérifié par VG. | patch |
| 35 | VG : période à cheval sur deux années non testée côté serveur | medium | Vérifié par VG. | patch |
| 36 | VG : changement de pays dans Réglages → l'onglet relit les jours fériés : non testé | medium | Vérifié par VG. | patch |
| 37 | VG : priorité ajout à la main > date corrigée non testée | low | Vérifié par VG ; une assertion. | patch |
| 38 | BH : « Recharger » pendant une panne remplace la liste officielle par python-holidays | false | Conforme à l'intention figée (« injoignable bascule sur python-holidays pour cette année-là ») ; bandeau affiché, corrections gardées, nouveau « Recharger » possible. | rejeté |
| 39 | BH, VG, ECH : un ajout à la main écrase un ajout du même jour ou masque une date corrigée ; un Rétablir masqué par priorité | low | Priorité voulue (constat 21) ; le résultat reste visible dans la liste. | rejeté (carried 21) |
| 40 | ECH : décaler sur le jour d'une date supprimée, puis Rétablir sans effet visible | low | Enchaînement rare ; correctif = nouvelle règle d'occupation. | rejeté |
| 41 | BH, ECH : date « consulté le » et « dernière consultation » | false | carried 19. | rejeté |
| 42 | BH : repli python-holidays jamais retenté automatiquement (Japon hors horizon, panne) | false | carried 20 : aucun appel réseau hors chargement ou rechargement (intention). | rejeté |
| 43 | BH : pays de l'ancienne liste absents de python-holidays | false | VG : 0 pays perdu (119 anciens, tous dans les 250). | rejeté |
| 44 | BH, ECH : premier chargement en échec, aucune relance possible | low | React Query relance seul et au retour du focus. | rejeté |
| 45 | BH, ECH : année UTC du serveur et année locale du navigateur | low | carried 18. | rejeté |
| 46 | BH : imports de `test_establishment_settings.py` | low | carried 23. | rejeté |
| 47 | BH, ECH : corrections orphelines non supprimables | low | carried 17. | rejeté |
| 48 | BH : CSV japonais retéléchargé pour chaque année | low | Une requête par chargement ou rechargement seulement. | rejeté |
| 49 | ECH : erreurs python-holidays (repli, noms anglais) → 500 | false | carried 15 ; noms anglais JP vérifiés par les tests. | rejeté |
| 50 | ECH : page 404 de l'API France pour une année non publiée | low | carried 13. | rejeté |
| 51 | ECH : deux lignes du même jour dans le CSV japonais | low | Fichier gouvernemental, un jour par ligne ; carried 28. | rejeté |
| 52 | ECH : Réglages en erreur → chargement sans fin | low | carried 30. | rejeté |
| 53 | ECH : ajout dans une autre année que celle affichée → liste inchangée | low | Le toast confirme l'ajout ; l'autre année est relue (correctif 6). | rejeté |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
