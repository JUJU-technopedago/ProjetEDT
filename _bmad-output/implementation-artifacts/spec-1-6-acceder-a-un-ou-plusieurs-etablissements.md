---
title: 'Story 1.6 : Accéder à un ou plusieurs établissements'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_commit: '77a945ea1eb0f288310dd7402db6e959c5882a74'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Une installation ne connaît ni établissement ni appartenance : impossible d'accueillir plusieurs Alliances isolées, et les tables métier de l'epic 2 n'ont rien à quoi se rattacher (FR28, AD-19).

**Approach:** Créer `establishment` et `account_establishment` (migration `0002`), les commandes d'exploitation, `GET /api/establishments` et une dépendance d'appartenance réutilisable ; côté SPA, placer toutes les pages sous `/e/:establishmentId/…`, résoudre `/` vers le bon établissement, et faire de la marque un sélecteur.

## Boundaries & Constraints

**Always:**
- **Tables :** `establishment(id, name String(80) non vide, created_at UTC)` — nom non unique ; `account_establishment(account_id, establishment_id)` clé primaire composée, deux FK `ondelete CASCADE`. Ports et dataclasses `Establishment(id, name)` dans `domain/`, dépôt `SqlEstablishmentRepository` dans `adapters/db/`, cas d'usage `application/establishments.py`.
- **CLI :** `edt create-establishment <nom>` (affiche l'identifiant créé), `edt list-establishments` (id, nom, comptes rattachés), `edt grant --username <compte> --establishment <id>` et `edt revoke …` (mêmes options que `create-account` ; idempotents ; compte ou établissement inconnu → message clair, code 1, rien n'est écrit).
- **API :** `GET /api/establishments` → `[{id, name}]` du compte, triés par nom ; `GET /api/establishments/{establishment_id}` → `{id, name}`. Dépendance `require_establishment` (dans `web/`) : appartenance vérifiée à chaque requête, sinon `404 ETABLISSEMENT_INTROUVABLE` (inexistant ou non rattaché, réponse identique) ; elle pose `request.state.establishment_id`, que le journal d'accès ajoute à sa ligne. Toute route métier future l'utilise.
- **Garde-fou :** un test parcourt `Base.metadata` et échoue si une table hors {`account`, `auth_session`, `establishment`, `account_establishment`} n'a pas de colonne `establishment_id` non nulle avec FK vers `establishment`.
- **SPA :**
  - routes `/e/:establishmentId/mois`, `/e/:establishmentId/etablissement` ; `/` résout : dernier établissement mémorisé (`localStorage`) s'il est encore dans la liste, sinon le seul, sinon `/etablissements` (liste nom, un clic y entre) ; liste vide → la même page affiche « Aucun établissement ne vous est encore ouvert. Contactez la personne qui gère l'application. » et « Se déconnecter » ;
  - `:establishmentId` absent de la liste → page introuvable avec lien vers `/` ;
  - marque : nom de l'établissement actif ; avec plusieurs, bouton à chevron ouvrant un `DropdownMenu` (actif coché ; un choix ouvre `/e/{id}/mois` et le mémorise) ; avec un seul, lien vers sa page Établissement ;
  - `/mois` et `/etablissement` (anciens liens, `next`) redirigent vers la même section de l'établissement résolu.
- Textes dans `i18n/fr.json`, code au registre, `schema.d.ts` régénéré ; focus sur le `<h1>` de la nouvelle page à chaque navigation entre pages (décision 2.1).

- **Comptes existants (décision 2026-12-01) :** la migration `0002` ne crée aucun établissement ni rattachement ; après la mise à jour, l'exploitant lance `create-establishment` puis `grant` (procédure dans `deploy/README.md`), et d'ici là le compte voit « Aucun établissement ». Spec gardée en un seul bloc (décision 2026-12-01).

**Never:** pays, logo, seuil ou page Réglages (story 2.1) ; rôles, gestion des membres dans l'interface, suppression d'établissement (epic 8) ; établissement actif gardé dans la session serveur ou un store global ; 403.

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Création | `create-establishment "Alliance de Lyon"` | ligne créée, id affiché | nom vide ou > 80 → refus, rien n'est écrit |
| Rattacher | `grant julien 1` deux fois | une seule ligne | compte ou id inconnu → refus |
| Retirer | `revoke julien 1` | ligne supprimée ; requête suivante de julien sur 1 → 404 | — |
| Un seul | julien rattaché à 1, ouvre `/` | `/e/1/mois`, marque « Alliance de Lyon » | — |
| Plusieurs | rattaché à 1 et 2, dernier = 2 | `/e/2/mois` ; menu de la marque liste 1 et 2 | dernier révoqué → liste de choix |
| Aucun | aucun rattachement | `/etablissements` avec le message et « Se déconnecter » | — |
| Isolation | julien non rattaché à 3 | `GET /api/establishments/3` → 404 `ETABLISSEMENT_INTROUVABLE` ; `/e/3/mois` → page introuvable | même réponse si 3 n'existe pas |
| Ancien lien | `/etablissement` | `/e/{résolu}/etablissement` | — |

</frozen-after-approval>

## Code Map

- `server/src/edt/adapters/db/models.py` -- `Base`, `NAMING_CONVENTION`, `UTCDateTime`, `AccountRow` : ajouter `EstablishmentRow`, `AccountEstablishmentRow`.
- `server/src/edt/adapters/db/migrations/versions/0001_account_and_auth_session.py` -- modèle de migration (contraintes nommées explicitement) ; nouvelle `0002_establishment.py`, `down_revision="0001"`. `tests/test_migrations.py` compare migrations et modèles.
- `server/src/edt/adapters/db/repositories.py` -- style : `with self._sf() as s` / `self._sf.begin()`, conversion en dataclasses du domaine.
- `server/src/edt/domain/ports.py`, `domain/codes.py` (`Code(StrEnum)` groupé par story), `i18n/fr.json` (`codes`, `app.shell.brandUnconfigured` à retirer) ; `tests/test_codes_catalogue.py`.
- `server/src/edt/application/auth.py` -- `SessionInfo` n'a pas `account_id` : l'ajouter (présent dans `AuthSession`).
- `server/src/edt/web/app.py` -- routeur `/api` protégé, câblage dans `_lifespan` (`application.state.*`) ; `web/auth.py` (`current_session`, `PUBLIC_ROUTES`) ; `web/errors.py` (`ApiError`) ; `web/access_log.py` l.50-62 (champs de la ligne). Nouveau `web/establishments.py`.
- `server/src/edt/cli.py` -- `_create_account` (ouverture base + migration, `CliError`, `MESSAGES`), `build_parser` ; `tests/test_cli.py`.
- `server/tests/conftest.py` -- fixtures `account`, `auth_client`, helpers `query`/`execute` ; `test_auth_api.py` l.123-145 (toute route `/api` exige une session : les nouvelles routes y passent).
- `app/src/App.tsx` -- routes, index `Navigate to="/mois"` ; `features/shell/AppLayout.tsx` (`NAV_ITEMS`, marque) ; `features/shell/NotFoundPage.tsx` (lien `/mois`) ; `features/auth/next.ts`, `LoginPage.tsx` ; `features/months/MonthsPage.tsx`, `features/establishment/EstablishmentPage.tsx`.
- `app/src/components/ui/` -- pas de `dropdown-menu` : l'ajouter (shadcn, paquet `radix-ui` comme les autres).
- `app/src/test/http.tsx` -- `mockApi`, `renderWithProviders`, `LocationProbe` ; `api/client.ts` (`ApiRequestError`).
- `deploy/README.md`, `README.md` -- commandes d'exploitation.

## Tasks & Acceptance

**Execution:**
- [x] `server/src/edt/domain/ports.py`, `domain/codes.py`, `i18n/fr.json` -- `Establishment`, port, `ETABLISSEMENT_INTROUVABLE`.
- [x] `server/src/edt/adapters/db/` -- modèles, dépôt, migration `0002`.
- [x] `server/src/edt/application/establishments.py`, `application/auth.py` -- cas d'usage ; `account_id` dans `SessionInfo`.
- [x] `server/src/edt/web/establishments.py`, `app.py`, `access_log.py` -- routes, dépendance, journal ; `app/src/api/schema.d.ts` régénéré.
- [x] `server/src/edt/cli.py` -- quatre commandes.
- [x] `app/src/components/ui/dropdown-menu.tsx`, `features/establishments/` (résolution de `/`, page de choix, hook de liste, mémorisation), `App.tsx`, `features/shell/` -- routes `/e/:id`, marque, focus `<h1>`.
- [x] `deploy/README.md`, `README.md` -- exploitation.
- [x] Tests -- serveur : une ligne de la matrice par test + garde-fou `establishment_id` ; SPA : un seul, plusieurs, aucun, dernier révoqué, isolation, ancien lien, menu de la marque, focus.

**Acceptance Criteria:**
- Given une base neuve et deux comptes rattachés à des établissements différents, when chacun se connecte, then chacun ne voit que le sien et reçoit 404 sur l'autre.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent.

## Implementation Notes

- **Plusieurs comptes :** `AuthService.create_account` refusait tout second compte (story 1.2) ; désormais il ne refuse qu'un identifiant déjà pris (FR-27 révisée, critère « deux comptes »). Message CLI et aide ajustés ; tests `test_plusieurs_comptes`, `test_identifiant_deja_pris`, `test_creation_d_un_second_compte`.
- **Focus :** `PageTitle` pose le focus sur le `<h1>` à chaque navigation (`location.key !== 'default'`), pas au premier chargement ; une redirection depuis `/` compte comme une navigation.
- **Identifiant non numérique** dans le chemin de l'API : `422 REQUETE_INVALIDE` (validation FastAPI), pas 404 ; côté SPA, page introuvable.
- **Tests de sauvegarde :** la fausse migration « 0002 » de `test_backup.py` est renumérotée « 9999 » (collision avec la vraie).
- **`deploy/smoke-test.sh`** exerce `create-establishment`, `grant`, `list-establishments` dans le conteneur (CI seulement).
- Test « anciens liens » `/e/2` rendu stable (attente de la redirection d'index).

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | verif | Repli « liste en cache gardée si le rafraîchissement échoue » non testé | medium | `EstablishmentsGate` teste `data` avant l'erreur ; aucun test avec succès puis échec | patch |
| 2 | blind, edge | Choisir l'établissement actif depuis ses mois : focus perdu (sur `<body>`) | medium | `chosen.current = true` empêche le retour au déclencheur ; même chemin, donc `PageTitle` ne refocalise pas | patch |
| 3 | blind | Menu en cases à cocher (`menuitemcheckbox`) pour un choix unique | low | `DropdownMenuCheckboxItem` ; `RadioItem` disponible ; remplacement direct | patch |
| 4 | blind | Tri par nom insensible à la casse mais pas aux accents (« École » après « Z ») | medium | `list_for_account` : `casefold()` seul ; noms français visibles dans le choix et le menu | patch |
| 5 | edge | Focus sur le `<h1>` au premier chargement si `/` redirige, et au rechargement d'une page | medium | `location.key !== 'default'` : une redirection `replace` ou un `history.state` restauré change la clé ; décision 2a « pas au premier chargement » | patch |
| 6 | verif, blind, edge | `AccountRepository.count()` n'a plus d'appelant | low | Seule définition dans `repositories.py` ; suppression directe | patch |
| 7 | verif, blind, edge | Docstring de `_ajouter_compte` périmée (« n'en crée qu'un ») | low | Plusieurs comptes acceptés désormais ; correction directe | patch |
| 8 | blind | `epic-1-context.md` décrit `grant <compte> <établissement>` en positionnel | low | La CLI, les README et la spec utilisent `--username … --establishment` ; correction directe | patch |
| 9 | blind, edge | Liste en cache 60 s : un accès retiré garde la coquille, aucune gestion partagée de `ETABLISSEMENT_INTROUVABLE` | low | Sans route métier en 1.6, la coquille est vide ; le dommage apparaît avec les routes de l'epic 2 | defer |
| 10 | blind, edge | Identifiant hors 64 bits : 500 (API) ou trace (CLI) | low | Requête forgée ou faute de frappe de 20 chiffres ; correctif = bornes nouvelles | rejet (low) |
| 11 | edge, blind | Identifiant non numérique dans l'API : 422 au lieu de 404, non testé | low | 422 ne révèle aucune existence ; comportement noté dans la spec | rejet (low) |
| 12 | verif | `int()` de la CLI accepte `1_0`, `+1` | low | Saisie de l'exploitant ; garde supplémentaire | rejet (low) |
| 13 | blind, edge | Noms avec tabulation ou caractères de contrôle | low | Saisie de l'exploitant ; garde supplémentaire | rejet (low) |
| 14 | blind | La base n'impose pas 80 caractères | low | Seul le service écrit ; garde supplémentaire | rejet (low) |
| 15 | blind | Écran « Établissements indisponibles » sans bouton | low | Le rechargement suffit ; panne serveur rare | rejet (low) |
| 16 | blind | Lien « Revenir aux mois de planification » vers `/` hors coquille | low | `/` mène aux mois dans le cas courant | rejet (low) |
| 17 | blind | sprint-status `in-progress` et spec `in-review` divergent | false | Le statut sprint suit l'étape 5 du workflow | rejet |
| 18 | blind | Test de fumée : identifiant 1 en dur | low | Base neuve dans le test | rejet (low) |
| 19 | blind | Garde-fou lu sur les modèles seulement | false | `test_migrations` impose l'égalité migrations = modèles | rejet |
| 20 | blind | Dernier établissement partagé entre comptes du même navigateur | false | Il n'est suivi que s'il est dans la liste du compte connecté | rejet |
| 21 | blind | Clé `LAST_KEY` dupliquée dans le test | low | Hygiène de test | rejet (low) |
| 22 | edge | `grant` concurrents : `IntegrityError` | low | Deux exploitants simultanés sur la même paire | rejet (low) |
| 23 | edge | `list-establishments` : `KeyError` si création entre deux lectures | low | Course entre deux commandes d'exploitation | rejet (low) |
| 24 | edge | `create-account` concurrents même identifiant : trace | low | Course improbable ; contrainte d'unicité protège la base | rejet (low) |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
