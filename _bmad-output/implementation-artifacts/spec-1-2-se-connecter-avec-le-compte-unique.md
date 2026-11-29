---
title: 'Story 1.2 : Se connecter avec le compte unique'
type: 'feature'
created: '2026-11-29'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '8c0bfad76bc4360febd887de4be3a5b8eb365181'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** L'application est ouverte à tous : aucun compte, aucune session, et l'API répond sans contrôle (FR27, NFR9).

**Approach:** Poser la première base SQLite (SQLAlchemy + Alembic), un compte unique créé par `edt create-account` (Argon2id), une session aléatoire en base dans un cookie `HttpOnly; Secure; SameSite=Strict` à expiration glissante, une dépendance d'authentification au routeur `/api`, et côté SPA un écran de connexion avec retour à la page d'origine (AD-14, AD-16, AD-17, UX-DR37).

## Boundaries & Constraints

**Always:**
- Hexagonal (AD-2) : cas d'usage dans `application/auth`, ports dans `domain/ports`, SQLAlchemy dans `adapters/db`, Argon2 dans `adapters/security`, FastAPI dans `web/`.
- Base : un fichier SQLite (`EDT_DATABASE_PATH`, défaut `server/data/edt.sqlite`, ignoré par Git), WAL et clés étrangères ; schéma par migration Alembic commitée uniquement, appliquée au démarrage du serveur et par la CLI.
- Session : jeton aléatoire de 32 octets (`secrets`) dans le cookie `edt_session` ; la table `auth_session` ne stocke que son SHA-256, l'échéance et la dernière activité. Chaque réponse authentifiée porte l'échéance dans l'en-tête `X-Session-Expires-At` (UTC ISO 8601) ; `GET /api/auth/session` renvoie `{username, expires_at}`.
- Limitation (décision de Julien après revue, 2026-11-29) : 5 échecs en 15 minutes depuis une même adresse IP bloquent cette adresse 15 minutes ; un plafond global de 50 échecs en 15 minutes bloque toutes les connexions 15 minutes. En mémoire (un seul worker, AD-6), essais en cours comptés sous verrou (aucun essai parallèle ne passe la limite) ; réponse `429 TROP_DE_TENTATIVES` avec `wait_minutes`. L'adresse est celle du client TCP ; la story 1.4 déclarera Caddy comme proxy fiable (`X-Forwarded-For`).
- Codes ajoutés au registre et au catalogue : `IDENTIFIANTS_INCORRECTS` (401), `NON_AUTHENTIFIE` (401, aucune session ou session inconnue), `SESSION_EXPIREE` (401), `TROP_DE_TENTATIVES` (429), `ORIGINE_REFUSEE` (403), `MOT_DE_PASSE_TROP_COURT` et `MOT_DE_PASSE_TROP_COURANT` (CLI).
- `--reset` remplace le mot de passe et supprime toutes les sessions. Mot de passe saisi par `getpass` (deux fois) ou par `--password-stdin` ; jamais en argument ni dans les journaux.
- SPA : React Router 8 (mode déclaratif) et TanStack Query 5 ; route `/login` ; `next` n'accepte qu'un chemin interne (commence par `/`, ni `//` ni `/\`) ; un intercepteur openapi-fetch renvoie vers `/login?next=…` sur `NON_AUTHENTIFIE` ou `SESSION_EXPIREE`, jamais pour l'appel de connexion lui-même.
- `/api/docs` et `/api/openapi.json` servis seulement quand `EDT_ENVIRONMENT=development` ; `gen:api` continue d'appeler `app.openapi()` directement.

**Décisions de Julien (2026-11-29) :**
- `GET /api/health` est **protégé** comme les autres routes : la seule route publique est `POST /api/auth/login` (AD-16 à la lettre). La story 1.4 fera son healthcheck Docker sans cette route.
- Durée de session glissante : **8 h** sans activité (`EDT_SESSION_TTL_HOURS`, défaut `8`).
- Spécification gardée en un seul bloc (~2 500 tokens).
- Le produit est destiné à être commercialisé : la sécurité des connexions est renforcée dès cette story, sans changer le périmètre V1 du PRD (un seul compte) :
  - **Déconnexion :** `POST /api/auth/logout` supprime la session côté serveur et efface le cookie ; bouton « Se déconnecter » sur la page d'accueil protégée (la story 1.3 le déplacera dans la coquille).
  - **Règle de mot de passe :** 12 caractères au minimum, refus des mots de passe courants (liste publique d'au moins 1 000 entrées, source et licence citées dans le fichier), règle pure dans `domain/` ; appliquée par `edt create-account` et `--reset`.
  - **Anti-CSRF :** toute requête `POST`, `PUT`, `PATCH` ou `DELETE` vers `/api/*` est refusée en `403 ORIGINE_REFUSEE` si son en-tête `Origin` ne correspond pas à l'hôte servi, ou si `Sec-Fetch-Site` vaut `cross-site` ; en plus de `SameSite=Strict`.
  - **En-têtes de sécurité** sur toutes les réponses : `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy: frame-ancestors 'none'`, `Referrer-Policy: same-origin` ; `Cache-Control: no-store` sur `/api/*` (HSTS viendra avec Caddy en 1.4).
  - **Schéma multi-comptes :** la table `account` accepte plusieurs comptes (`username` unique, `auth_session.account_id` en clé étrangère avec suppression en cascade) ; la limite à un seul compte est une règle du cas d'usage, pas du schéma.
- Multi-utilisateurs, rôles, plusieurs établissements, double authentification, récupération par courriel et journal d'audit : hors de cette story, à traiter par `/bmad-correct-course` (noté dans `deferred-work.md`).

**Never:** gestion d'utilisateurs, rôles, inscription ou récupération par courriel ; shadcn et coquille (story 1.3) ; sauvegarde avant migration (story 1.4) ; jeton signé à la place de la table.

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Création | `edt create-account --username julien`, aucun compte | compte créé, hash Argon2id, mot de passe absent de la base en clair | un compte existe déjà → refus, conseil `--reset` |
| Réinitialisation | `--reset`, compte existant | nouveau hash, toutes les sessions supprimées | aucun compte → refus |
| Connexion valide | `POST /api/auth/login` bon couple | `204`, cookie `edt_session` posé avec `HttpOnly; Secure; SameSite=Strict` | — |
| Identifiants faux | mauvais mot de passe ou identifiant | `401 IDENTIFIANTS_INCORRECTS`, même réponse dans les deux cas | — |
| Force brute | 6ᵉ essai en 15 min après 5 échecs | `429 TROP_DE_TENTATIVES {wait_minutes}`, même avec le bon mot de passe | — |
| Sans session | `GET` sur toute route `/api/*` protégée, sans cookie | `401 NON_AUTHENTIFIE` | — |
| Session expirée | cookie d'une session échue | `401 SESSION_EXPIREE`, ligne supprimée | — |
| Glissement | requête authentifiée | échéance repoussée de la durée de session, `X-Session-Expires-At` présent | — |
| Retour interne | `/login?next=/etablissement` puis connexion | arrivée sur `/etablissement` | `next=//evil.com` ou `https://…` → `/` |
| Mot de passe faible | `create-account` ou `--reset` avec 11 caractères, ou un mot de passe de la liste courante | refus avec la raison, rien n'est écrit | — |
| Déconnexion | `POST /api/auth/logout` avec session | `204`, ligne `auth_session` supprimée, cookie effacé ; l'ancien cookie rend ensuite `401 NON_AUTHENTIFIE` | — |
| Requête d'un autre site | `POST /api/auth/login` avec `Origin: https://evil.example` ou `Sec-Fetch-Site: cross-site` | `403 ORIGINE_REFUSEE`, aucune session créée | — |
| En-têtes | toute réponse | en-têtes de sécurité présents ; `Cache-Control: no-store` sur `/api/*` | — |
| Échec SPA | identifiants faux à l'écran | « Identifiant ou mot de passe incorrect », mot de passe vidé, identifiant gardé | — |

</frozen-after-approval>

## Code Map

- `server/src/edt/config.py` -- `Settings` frozen+slots ; ne passer chaque champ qu'à partir de l'environnement (le piège du descripteur `slots` a été corrigé en 1.1) ; ajouter `database_path`, `session_ttl_hours`.
- `server/src/edt/domain/codes.py` + `i18n/fr.json` -- registre et catalogue ; le test `test_codes_catalogue.py` vérifie les deux sens.
- `server/src/edt/web/app.py` -- `create_app()`, `router` (`/api`), `error_response(status, code, params, details, headers)` à réutiliser ; `docs_url`/`openapi_url` à conditionner.
- `server/pyproject.toml` -- contrats import-linter listant les modules à la main : ajouter `edt.adapters.security` aux listes `sqlalchemy`/`ortools`, et un contrat « `argon2` seulement dans `adapters.security` ». Script `edt` (`[project.scripts]`).
- `server/tests/conftest.py` -- fixture `client` ; à faire tourner sur une base temporaire par test et `base_url="https://testserver"` (sinon httpx ne renvoie pas un cookie `Secure`).
- `app/src/api/client.ts` -- client openapi-fetch unique, y brancher l'intercepteur 401 ; `app/src/i18n.ts` `t()` ; `app/src/App.tsx` page santé actuelle, qui devient la page protégée d'accueil.
- `.gitignore` -- ajouter `server/data/`.
- `server/tests/test_health.py` -- les tests de santé et d'absence de CORS passent désormais par une session (fixture client authentifié) ; la santé sans cookie doit rendre `401 NON_AUTHENTIFIE`.

## Tasks & Acceptance

**Execution:**
- [x] `server/pyproject.toml`, `server/uv.lock` -- ajouter `sqlalchemy~=2.1`, `alembic~=1.20`, `argon2-cffi` ; script `edt = "edt.cli:main"` ; contrats import-linter ci-dessus.
- [x] `server/src/edt/config.py` -- `database_path`, `session_ttl_hours` (défaut `8`).
- [x] `server/src/edt/domain/ports.py`, `domain/codes.py` -- ports `AccountRepository`, `SessionRepository`, `PasswordHasher`, `Clock` ; quatre nouveaux codes.
- [x] `server/src/edt/domain/password_policy.py`, `domain/common_passwords.txt` -- règle de mot de passe pure (longueur, liste courante comparée sans tenir compte de la casse).
- [x] `server/src/edt/application/auth.py` -- cas d'usage : créer/réinitialiser le compte (règle de mot de passe), se connecter (limitation incluse), valider et faire glisser une session, se déconnecter.
- [x] `server/src/edt/adapters/db/` -- moteur SQLite (WAL, `foreign_keys=ON`), modèles `account` et `auth_session`, dépôts.
- [x] `server/alembic.ini`, `server/migrations/` -- première migration (`account`, `auth_session`).
- [x] `server/src/edt/adapters/security/argon2.py` -- `PasswordHasher` Argon2id.
- [x] `server/src/edt/cli.py` -- `edt create-account [--reset] --username … [--password-stdin]` ; applique les migrations avant d'agir.
- [x] `server/src/edt/web/auth.py`, `web/app.py` -- `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/session`, dépendance au routeur `/api` avec liste blanche explicite, en-tête `X-Session-Expires-At`, middleware anti-CSRF et en-têtes de sécurité, migrations au démarrage (lifespan).
- [x] `server/tests/` -- un test par ligne de la matrice ; test qui parcourt `app.routes` et exige `401` sans cookie pour chaque route `/api/*` hors liste blanche ; tests unitaires des cas d'usage avec horloge factice.
- [x] `app/package.json` -- `react-router@^8.5`, `@tanstack/react-query@^5.108`.
- [x] `app/src/main.tsx`, `app/src/App.tsx`, `app/src/features/auth/` -- routeur, `QueryClientProvider`, garde de session, page `/login` (UX-DR37, textes du catalogue), validation de `next`, bouton « Se déconnecter » sur l'accueil.
- [x] `app/src/api/client.ts` -- intercepteur 401 ; `schema.d.ts` régénéré.
- [x] `README.md` -- créer le compte en dev, variables `EDT_*`.

**Acceptance Criteria:**
- Given un clone propre, when `edt create-account` puis `uv run uvicorn` et `npm run dev`, then la SPA affiche la connexion, puis l'accueil après connexion, et un rechargement garde la session.
- Given la base, when on l'inspecte, then aucun mot de passe ni jeton de session n'y figure en clair.
- Given la CI, when elle tourne, then pytest, import-linter, oxlint, `tsc`, build et contrat passent.

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm ci && npm run lint && npm run typecheck && npm run build` -- tout passe.
- `npm --prefix app run gen:api && test -z "$(git status --porcelain app/src/api/schema.d.ts)"` -- aucune différence.

## Implementation Notes

- FastAPI 0.165 inclut les routeurs paresseusement (`_IncludedRouter`) : `app.routes` ne liste pas les routes `/api`, et `scope["route"].path` est relatif au sous-routeur. La liste blanche compare donc `(méthode, chemin demandé)` **et** l'identité de la fonction servie ; le test « toute route exige une session » parcourt le schéma OpenAPI (une route `include_in_schema=False` lui échapperait).
- `error_response` et `ErrorResponse` vivent dans `web/errors.py` (réexportés par `web/app.py`) pour éviter un import circulaire avec `web/auth.py`.
- En-têtes de sécurité, anti-CSRF et `X-Session-Expires-At` sont posés par un middleware ASGI pur (`web/security.py`) qui rend aussi les 500, pour que ces réponses portent les en-têtes.
- `Origin` absent n'est pas refusé (clients hors navigateur, CLI) ; `Origin: null` l'est. La comparaison porte sur l'hôte (`Host`), pas sur le schéma (TLS terminé par Caddy en 1.4).
- ~~Limitation des connexions globale (pas par IP)~~ : remplacée après revue par la limite par IP + plafond global (voir « Corrections après revue »).
- Liste des mots de passe courants : 2 000 entrées de ≥ 12 caractères extraites de SecLists (xato-net 1M, MIT) ; la liste « 10k » ne contient que 10 entrées de cette longueur.
- Cookie de session sans `Max-Age` (cookie de navigateur) ; l'échéance de 8 h glissante est portée par la base.
- Lignes SPA de la matrice (« Retour interne », « Échec SPA ») : tests Vitest (jsdom, Testing Library) dans `app/src/features/auth/next.test.ts` et `LoginPage.test.tsx`, lancés par `npm test` en CI. Le `fetch` simulé est posé avant l'import du client, car openapi-fetch le capture à la création.

Corrections après revue (2026-11-29) :

- Serveur — limitation : 5 échecs en 15 min par adresse IP du client TCP (`request.client.host`) bloquent cette adresse 15 min ; 50 échecs en 15 min au total bloquent toutes les connexions 15 min. Chaque essai est réservé sous verrou avant la vérification Argon2 et compte dans la limite tant qu'il est en cours : des essais parallèles ne dépassent plus la limite (test à 20 fils). Les compteurs d'une adresse revenue au repos sont oubliés.
- Serveur — hash factice calculé dans `AuthService.__init__` (même coût dès le premier identifiant inconnu) ; sessions échues purgées à chaque connexion réussie (`SessionRepository.delete_expired`) ; une connexion avec un cookie encore valide supprime l'ancienne session ; identifiant débarrassé de ses espaces à la connexion comme à la création ; constante `SESSION_EXPIRES_STATE` utilisée partout ; cookie renommé `__Host-edt_session` (Secure, Path=/, sans Domain).
- Serveur — tests ajoutés : réécriture du hash quand `needs_rehash`, blocage après 5 échecs avec identifiant inconnu, isolement par IP, plafond global, essais parallèles, purge, remplacement de session, identifiant avec espaces, et conformité migrations ↔ modèles (`compare_metadata`).
- SPA — « Se déconnecter » ne navigue qu'en cas de succès ; sinon il reste sur la page et affiche `app.auth.logoutFailed` (`role="alert"`), car le cookie HttpOnly reste valide.
- SPA — `RequireSession` affiche son contenu tant qu'une session est en cache, même si un rafraîchissement échoue (hors 401, qui redirige toujours) ; `/login` redirige vers `safeNext(next)` quand la session existe déjà ; `safeNext` refuse `/login` sans tenir compte de la casse ni des « / » finaux.
- SPA — le gestionnaire 401 de l'application lit la position du routeur (et non `window.location`) ; `isLoginPath` partagé par l'intercepteur et l'application.
- SPA — tests : configuration Vitest dans `vite.config.ts` (jsdom, `src/test/setup.ts` qui pose le `fetch` simulé avant l'import du client) et utilitaires `src/test/http.tsx` ; tests de l'intercepteur, de `RequireSession`, de `LogoutButton`, des messages 429 et générique de `LoginPage`, et des nouveaux cas de `safeNext`. Règle oxlint `only-export-components` désactivée pour les fichiers de test.

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | blind, edge | Essais parallèles : la limite de 5 échecs est contournée | high | Vérifié : 20 essais simultanés, 20 vérifiés (`check` et `record_failure` séparés par Argon2) | patch |
| 2 | blind, edge | Blocage global : un inconnu peut bloquer le seul compte | medium | La spec ne fixait pas la portée | intent_gap → résolu par Julien (IP + plafond global), puis patch |
| 3 | blind, edge | Sessions échues ou abandonnées jamais purgées | medium | Suppression seulement si le jeton revient ou à la déconnexion | patch |
| 4 | blind, edge | Nouvelle connexion avec un cookie valide : l'ancienne session reste | low | Correction directe dans la route | patch |
| 5 | blind | Premier essai sur identifiant inconnu plus lent (hash factice paresseux) | low | `_dummy_hash` calculé au premier appel | patch |
| 6 | blind, edge | Déconnexion affichée comme réussie même si la requête échoue | medium | `onSettled` navigue toujours ; le cookie reste valide | patch |
| 7 | blind, edge | `/login` affiche le formulaire à un utilisateur déjà connecté | low | Aucune lecture de session dans `LoginPage` | patch |
| 8 | edge | `RequireSession` remplace l'appli par « indisponible » sur un échec de rafraîchissement | medium | `isError` testé avant `data` | patch |
| 9 | edge | `next=/login/` ou `/LOGIN` ramène sur la connexion | low | Comparaison sensible à la casse et à la barre finale | patch |
| 10 | blind, edge | Identifiant nettoyé (`strip`) à la création, brut à la connexion | low | `cli.py:59` vs `LoginRequest` | patch |
| 11 | blind | Cookie sans préfixe `__Host-` | low | Durcissement direct, produit destiné à la vente | patch |
| 12 | verif | `SESSION_EXPIRES_STATE` importé mais littéral utilisé | low | `web/auth.py:15,70,135,151` | patch |
| 13 | verif | SPA : intercepteur 401, `RequireSession`, déconnexion, message `TROP_DE_TENTATIVES` sans test | medium | Aucun test n'importe ces modules (recherche du relecteur) | patch |
| 14 | verif | Branche `needs_rehash` sans test | medium | `FakeHasher.needs_rehash` toujours `False` | patch |
| 15 | verif | Échecs sur identifiant inconnu non testés pour le blocage | medium | Tous les tests de blocage utilisent `julien` | patch |
| 16 | verif | Pas de test migration ↔ modèles | low | `alembic check` passe à la main ; test direct avec `compare_metadata` | patch |
| 17 | blind, edge | Migrations et chemins relatifs aux sources : cassés hors installation éditable | medium | `parents[4]`, `parents[2]` | defer (1.4) |
| 18 | blind, edge | Anti-CSRF dépend d'un `Host` non réécrit | medium | Caddy conserve `Host` par défaut ; à vérifier en 1.4 | defer (1.4) |
| 19 | edge | `EDT_DATABASE_PATH` relatif dépend du dossier courant | low | Différence CLI / serveur possible | defer (1.4) |
| 20 | blind | `--reset` : deux écritures séparées | medium | Une panne entre les deux laisse les anciennes sessions | defer |
| 21 | blind, verif | Test « toutes les routes » via OpenAPI : une route `include_in_schema=False` y échappe | medium | FastAPI 0.165 ne liste pas les routes `/api` dans `app.routes` | defer |
| 22 | blind | `X-Session-Expires-At` non lu par la SPA (alerte avant expiration) | medium | UX : saisies signalées avant déconnexion ; aucune saisie avant l'epic 2 | defer |
| 23 | blind | CSP sans `default-src` ; HSTS absent | low | HSTS par Caddy (1.4) ; CSP complète quand le serveur sert la SPA (1.4) | defer (1.4) |
| 24 | blind | `/api/health` protégé | false | Décision de Julien | rejet |
| 25 | blind | Fichiers absents du diff | false | Exclus volontairement (liste de données testée, artefacts BMAD) | rejet |
| 26 | blind | Point final manquant à « Identifiant ou mot de passe incorrect » | false | Texte exact de l'UX (UX-DR37) | rejet |
| 27 | blind | Double redirection sur 401 | low | Même destination, sans effet visible | rejet (low) |
| 28 | blind | `Retry-After` arrondi à la minute | low | Au plus 59 s de trop | rejet (low) |
| 29 | edge | Mot de passe CLI > 1024 caractères | low | Cas improbable ; garde supplémentaire | rejet (low) |
| 30 | edge | Ctrl+C / Ctrl+D dans la CLI : trace brute | low | Rien n'est écrit ; cosmétique | rejet (low) |
| 31 | edge | Course entre deux `create-account` | low | Commande manuelle de l'exploitant | rejet (low) |
| 32 | edge | 404/405 sans session révèlent les routes | low | Routes publiques dans le dépôt ; aucune donnée exposée | rejet (low) |
| 33 | edge | Gestionnaire 401 non restauré au démontage | low | Un seul montage en production | rejet (low) |
| 34 | edge | Spec : « quatre nouveaux codes » | false | Correction de la spec elle-même | rejet |
| 35 | verif | Routes de `test_errors.py` hors du routeur protégé | low | Ces tests portent sur le format d'erreur | rejet (low) |
