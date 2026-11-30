---
title: 'Story 1.4 : Mettre l''application en ligne en HTTPS'
type: 'feature'
created: '2026-11-30'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '0bde4f41fc225f89feb49d94a570357898088a1c'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** L'application ne tourne qu'en local (uvicorn + Vite) : aucune image, aucun déploiement, aucun HTTPS ; le serveur dépend de chemins relatifs aux sources (migrations, base) et ne sait ni servir la SPA, ni écrire des journaux JSON, ni sauvegarder la base avant une migration (AD-14, AD-15, NFR sécurité).

**Approach:** Une image unique `python:3.14-slim` multi-arch (SPA compilée + paquet `edt` installé, migrations embarquées), publiée sur GHCR à chaque tag de version ; `deploy/compose.yaml` (`caddy` + `server`) avec Let's Encrypt, Caddy proxy fiable, HSTS ; le serveur sert la SPA, applique une CSP complète, journalise en JSON et sauvegarde la base avant toute migration. Inclut les éléments différés de 1.2 visés pour 1.4.

## Boundaries & Constraints

**Always:**
- **Chemins :** les migrations Alembic vivent dans le paquet (`edt/adapters/db/migrations/`, données de paquet) et sont trouvées par `importlib.resources`, installé ou non ; `server/alembic.ini` pointe dessus. `EDT_DATABASE_PATH` relatif est résolu une seule fois en absolu (dossier courant) dans `config.py` ; défaut `data/edt.sqlite`. Dans l'image : `EDT_DATABASE_PATH=/data/edt.sqlite`, `/data` sur un volume nommé.
- **SPA :** `EDT_SPA_DIR` (dans l'image `/app/spa`) ; si défini, le serveur sert les fichiers compilés sur `/` et renvoie `index.html` pour tout chemin hors `/api` et hors fichier existant ; `/api/*` inconnu reste `404 RESSOURCE_INTROUVABLE` JSON. `index.html` en `Cache-Control: no-cache`, `/assets/*` en `public, max-age=31536000, immutable`. Absent : rien n'est monté (dev avec Vite).
- **En-têtes :** CSP complète sur toutes les réponses : `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`. HSTS posé par Caddy : `max-age=31536000` (sans `includeSubDomains` ni `preload`).
- **Proxy :** uvicorn `--proxy-headers --forwarded-allow-ips='*'`, un seul worker ; le port du serveur n'est jamais publié (seul Caddy est joignable) ; Caddy conserve `Host` (défaut) et réécrit `X-Forwarded-For` (n'accepte pas celui du client). La limitation de connexion voit l'adresse réelle du client.
- **Sauvegarde avant migration :** au démarrage (serveur et CLI), si la base existe et que sa révision diffère de `head`, copie cohérente par l'API `backup` de SQLite dans `<dossier de la base>/backups/pre-migration-<révision>-<horodatage UTC>.sqlite` avant `upgrade` ; les 10 plus récentes sont gardées. Base neuve : pas de copie. Échec de copie : la migration n'a pas lieu et le serveur s'arrête avec un message explicite.
- **Journaux :** JSON sur stdout, une ligne par événement (`ts`, `level`, `logger`, `event`, champs) ; journal d'accès maison (méthode, chemin sans chaîne de requête, statut, durée en ms) à la place de celui d'uvicorn ; aucun nom de professeur, aucun identifiant de connexion, aucun cookie.
- **Image :** multi-étapes (Node 26 pour `npm ci && npm run build`, puis `python:3.14-slim` + `uv` pour installer `edt` non éditable, sans dépendances de dev) ; utilisateur non root ; `HEALTHCHECK` sur `GET /` (200) ; `CMD` uvicorn. Pas encore de Pango/HarfBuzz (exports : epic 5).
- **CI :** à chaque push, construction de l'image `linux/amd64` et test de fumée (conteneur lancé : `/` → 200 avec CSP, `/api/health` → 401, une route SPA profonde → `index.html`, journaux JSON) ; sur tag `v*.*.*`, publication multi-arch sur `ghcr.io/juju-technopedago/projetedt`. `caddy validate` sur le `Caddyfile`.
- **Documentation :** `deploy/README.md` : prérequis (VPS Linux UE, DNS vers le serveur, ports 80/443), `.env` à partir de `deploy/.env.example`, premier lancement, création du compte (`docker compose exec server edt create-account …`), mise à jour, retour au tag précédent (puis restauration si une migration a eu lieu — restauration : story 1.5).

**Décisions de Julien (2026-11-30) :**
- Mise à jour : la CI publie `X.Y.Z` **et** `latest` ; `compose.yaml` utilise `ghcr.io/juju-technopedago/projetedt:${EDT_IMAGE_TAG:-latest}` ; `docker compose pull && docker compose up -d` met à jour ; retour arrière en posant `EDT_IMAGE_TAG=<version précédente>` dans `.env`.
- Mise en ligne : la story livre l'image, la composition, la CI et la procédure, vérifiées en local avec Docker ; Julien met en ligne ensuite en suivant `deploy/README.md`.
- Spécification gardée en un seul bloc (~2 400 tokens).

**Never:** service `backup`, sauvegarde S3 et `deploy/restore` (story 1.5) ; WeasyPrint et ses bibliothèques ; CORS ; publication du port du serveur ; `--reload` ou plusieurs workers ; mise en production réelle par l'agent (aucun accès à un serveur).

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Image | conteneur lancé sans base | migrations appliquées, `/` → SPA (200), `/api/health` → 401 JSON | — |
| Route SPA profonde | `GET /etablissement` | `index.html`, `no-cache` | — |
| Fichier compilé | `GET /assets/index-x.js` | fichier, `immutable` | absent → 404 |
| API inconnue | `GET /api/inconnu` | `404 RESSOURCE_INTROUVABLE` JSON, jamais `index.html` | — |
| Sans SPA | `EDT_SPA_DIR` absent | `/` → 404 ; API inchangée | — |
| Base relative | `EDT_DATABASE_PATH=data/x.sqlite` | résolu en absolu au premier `get_settings()` | — |
| Migration due | base à une révision antérieure | copie `pre-migration-…sqlite` puis `upgrade` ; 11ᵉ copie → la plus ancienne supprimée | copie impossible → arrêt, base intacte |
| Base à jour | révision = `head` | aucune copie | — |
| Proxy | `X-Forwarded-For: 203.0.113.7` venant de Caddy | 5 échecs bloquent `203.0.113.7`, pas les autres clients | — |
| Anti-CSRF derrière Caddy | `POST` avec `Origin: https://<EDT_DOMAIN>` et `Host` conservé | accepté | autre origine → `403 ORIGINE_REFUSEE` |
| Journaux | toute requête | une ligne JSON par requête, sans chaîne de requête ni cookie | exception → ligne `level=error` JSON |

</frozen-after-approval>

## Code Map

- `server/src/edt/config.py` -- `Settings` frozen+slots, `SERVER_ROOT`/`DEFAULT_DATABASE_PATH` relatifs aux sources à supprimer ; ajouter `spa_dir: Path | None` ; résoudre `database_path` en absolu.
- `server/src/edt/adapters/db/engine.py` -- `MIGRATIONS_DIR = parents[4]/migrations` à remplacer par la ressource du paquet ; `upgrade_database()` : y insérer la sauvegarde avant migration (révision courante via `alembic.runtime.migration.MigrationContext`, `head` via `ScriptDirectory`).
- `server/migrations/` (`env.py`, `script.py.mako`, `versions/0001_…`) -- à déplacer dans `server/src/edt/adapters/db/migrations/` ; `server/alembic.ini` (`script_location`) ; `test_migrations.py` (comparaison modèles ↔ migrations) doit continuer de passer.
- `server/src/edt/web/app.py` -- `create_app()` : monter la SPA après le routeur `/api` ; 404 `/api/*` déjà JSON via `_http_exception_handler`.
- `server/src/edt/web/security.py` -- `SECURITY_HEADERS` : remplacer la CSP `frame-ancestors` seule par la CSP complète.
- `server/src/edt/web/auth.py` -- limitation par `request.client.host` : inchangée, uvicorn la nourrit depuis `X-Forwarded-For`.
- `server/src/edt/cli.py` -- applique les migrations : bénéficie de la sauvegarde via `upgrade_database`.
- `server/pyproject.toml` -- contrats import-linter : un nouveau module de journalisation (`edt/logging_config.py` ou `edt/web/…`) ne doit pas casser les couches ; build `uv_build` doit inclure les fichiers `.py`/`.mako` des migrations.
- `server/tests/conftest.py` -- fixture `client` sur base temporaire ; ajouter des tests SPA avec un `EDT_SPA_DIR` factice (`tmp_path`).
- `.github/workflows/ci.yml` -- jobs `serveur`, `spa`, `contrat` ; ajouter le job image + fumée ; nouveau `release.yml` sur tag.
- `README.md` -- tableau `EDT_*` (défaut `EDT_DATABASE_PATH` à corriger, ajouter `EDT_SPA_DIR`, `EDT_DOMAIN`, `EDT_IMAGE_TAG`).
- `.nvmrc` = `26`.

## Tasks & Acceptance

**Execution:**
- [x] `server/src/edt/adapters/db/migrations/`, `engine.py`, `server/alembic.ini` -- migrations embarquées, trouvées par `importlib.resources`.
- [x] `server/src/edt/config.py` -- `database_path` absolu, défaut `data/edt.sqlite`, `spa_dir`.
- [x] `server/src/edt/adapters/db/engine.py` (ou `adapters/db/backup.py`) -- sauvegarde avant migration, rétention 10, arrêt si échec.
- [x] `server/src/edt/web/spa.py`, `app.py` -- service de la SPA avec repli `index.html` et cache.
- [x] `server/src/edt/web/security.py` -- CSP complète.
- [x] `server/src/edt/logging_config.py` (+ branchement au démarrage et dans la CLI) -- journaux JSON, journal d'accès maison.
- [x] `deploy/Dockerfile`, `.dockerignore` -- image multi-étapes, non root, `HEALTHCHECK`.
- [x] `deploy/compose.yaml`, `deploy/Caddyfile`, `deploy/.env.example` -- `caddy` + `server`, volumes nommés (`edt-data`, `caddy-data`, `caddy-config`), HSTS, proxy.
- [x] `.github/workflows/ci.yml`, `.github/workflows/release.yml` -- image + fumée à chaque push, `caddy validate`, publication multi-arch sur tag.
- [x] `deploy/README.md`, `README.md` -- procédure et variables.
- [x] `server/tests/` -- une ligne de la matrice par test (sauf « Image », couverte par la fumée CI) ; script de fumée `deploy/smoke-test.sh` réutilisé en local et en CI.

**Acceptance Criteria:**
- Given Docker en local, when `docker build -f deploy/Dockerfile .` puis `deploy/smoke-test.sh`, then le test de fumée passe.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image et `caddy validate` passent.
- Given `deploy/README.md`, when on le suit sur un VPS UE avec un domaine, then on dispose de toutes les commandes pour installer, créer le compte, mettre à jour et revenir en arrière.

## Implementation Notes

- Migrations déplacées (`git mv`) dans `server/src/edt/adapters/db/migrations/` ; `alembic.ini` : `script_location = edt.adapters.db:migrations` ; la roue contient `env.py`, `script.py.mako` et `versions/`.
- `upgrade_database` : base à une révision inconnue des scripts (ancienne image sur base migrée) → `DatabaseNewerThanCodeError` avant toute copie ; base à jour ou neuve → aucune copie ; sinon `backup_before_migration` (fichier `.partial` puis renommage). Rétention : 10 copies, sans jamais supprimer la plus récente de chaque révision. Serveur et CLI s'arrêtent sur ces deux erreurs.
- SPA : `web/spa.py` (`SpaStaticFiles`, monté sur `/` après le routeur `/api`) ; refuse de démarrer si `index.html` manque. Les fichiers à la racine autres qu'`index.html` (ex. `favicon.svg`) sont servis en `no-cache`.
- Journaux : `edt/logging_config.py` (JSON, idempotent), `web/access_log.py` (le plus extérieur ; 499 `info` pour une requête annulée avant réponse, statut réel si l'exception survient après l'envoi de l'en-tête), `deploy/logging.json` pour les lignes de démarrage d'uvicorn. Le chemin résolu de la base est journalisé au démarrage. La CLI écrit aussi ses journaux JSON sur stdout.
- La CSP complète bloque Swagger UI (`/api/docs`, fichiers sur CDN) en développement ; accepté, la documentation de l'API reste disponible via `/api/openapi.json`.
- Image : trois étapes (Node 26 sur la plate-forme de build, `uv` 0.13, image finale uid 10001), `HEALTHCHECK` en Python (pas de curl dans l'image slim). Compose : journaux `json-file` plafonnés (10 Mo × 5).
- CI : job `image` (amd64, fumée, `caddy validate`, `docker compose config`) ; `ci.yml` appelable (`workflow_call`), groupe de concurrence `ci-${{ github.workflow }}-${{ github.ref }}` pour que la CI du tag et celle appelée par la publication ne s'annulent pas. `release.yml` : déclencheur `v[0-9]+.[0-9]+.[0-9]+`, `needs: ci`, fumée amd64 et arm64 (QEMU, `SMOKE_PLATFORM`, `SMOKE_HEALTH_TIMEOUT`) puis publication `X.Y.Z` + `latest`.
- Test de fumée : vérifie aussi la limitation par `X-Forwarded-For` (`.7` bloqué après 5 échecs, `.9` non).
- Vérifié en local : pytest (135), import-linter (7 contrats), contrat d'API, image + fumée, `caddy validate`, `docker compose config` ; pile complète Caddy + serveur en HTTPS sur `localhost` (HSTS, CSP, redirection 308, port du serveur non publié). Non vérifié : workflows sur GitHub, fumée arm64.

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | blind, edge | Image ancienne sur une base migrée (retour arrière) : copie faite, puis `upgrade` échoue (« Can't locate revision ») ; avec `restart: unless-stopped`, chaque redémarrage refait une copie et la rétention à 10 efface les vraies sauvegardes | high | `upgrade_database` compare seulement `current != head` ; `compose.yaml` relance en boucle | patch |
| 2 | blind, edge | Rétention aveugle à la révision : des copies répétées d'une même révision (migration qui échoue en boucle) évincent la seule copie d'un schéma antérieur | medium | `list_backups(...)[:-keep]` trie par horodatage seul | patch |
| 3 | blind, edge | `HEALTHCHECK` sur `GET /` ne touche pas la base ; dépend de `EDT_SPA_DIR` | false | Exigé par la spec (« `HEALTHCHECK` sur `GET /` ») et par la décision de 1.2 (`/api/health` protégée) ; `EDT_SPA_DIR` est toujours posé dans l'image | rejet |
| 4 | blind | Le contrôle de santé remplit le journal d'accès (~2 900 lignes/jour) | low | Borné par la rotation des journaux (n° 5) | rejet (low) |
| 5 | blind | Journaux des conteneurs sans limite de taille | medium | Aucun bloc `logging:` dans `compose.yaml` ; pilote `json-file` sans plafond, petit VPS | patch |
| 6 | blind | `--forwarded-allow-ips=*` : image lancée à la main avec `-p` → `X-Forwarded-For` falsifiable, limitation contournée | low | Sûr dans la composition (port jamais publié) ; une phrase d'avertissement suffit | patch |
| 7 | blind | `release.yml` publie sans pytest, lint, types ni Vitest | medium | Aucun `needs` vers la CI ; un tag sur un commit rouge publie `latest` | patch |
| 8 | blind, edge | `latest` déplacé par un tag de pré-version (`v1.0.0-rc.1`) ou un tag non semver (`v1.2.x`) | medium | Le filtre `v*.*.*` les accepte ; la production suit `latest` | patch |
| 9 | blind | `latest` déplacé par un tag correctif plus ancien poussé après | low | Rare ; documenter que `latest` = dernier tag publié | patch (avec 8) |
| 10 | blind, edge | Image arm64 (cible Oracle ARM) publiée sans test de fumée | medium | Les deux workflows ne testent que `linux/amd64` | patch |
| 11 | blind, edge | Aucune procédure de restauration alors que le retour arrière en exige une | false | Exclu par l'intention : restauration et `deploy/restore` relèvent de la story 1.5 ; le README le dit | rejet |
| 12 | blind | Sauvegardes sur le même volume que la base | false | Sauvegarde hors serveur (S3 UE) : story 1.5 | rejet |
| 13 | blind | Pas d'adresse ACME dans le Caddyfile | low | Let's Encrypt n'envoie plus d'avis d'expiration depuis 2025 ; aucune perte de fonction | rejet (low) |
| 14 | blind | Base par défaut relative au dossier courant : lancée depuis la racine, une seconde base vide est créée sans avertissement | low | Défaut exigé par la spec ; journaliser le chemin résolu au démarrage suffit | patch |
| 15 | blind | Images de base et actions non épinglées par empreinte | low | Une version n'est construite qu'une fois | rejet (low) |
| 16 | blind | Réglage des journaux d'uvicorn en double (`logging.json` et `configure_logging`) | low | Couvert par le test de fumée | rejet (low) |
| 17 | edge | `keep <= 0` : la rétention garde tout | false | Aucun appelant ne passe `keep` hors des tests | rejet |
| 18 | edge | Fichier étranger `pre-migration-*.sqlite` dans `backups/` | low | Dossier géré par l'application seule | rejet (low) |
| 19 | edge | Journal d'accès : exception après l'envoi de l'en-tête → `500` journalisé alors que le client a reçu `200` ; déconnexion (`CancelledError`) journalisée en `500` `error` | low | `status = 500` dans `except` et valeur par défaut ; correction directe | patch |
| 20 | edge | `/robots.txt` absent → `index.html` en 200 | false | Comportement exigé par la spec (« tout chemin hors `/api` et hors fichier existant ») | rejet |
| 21 | edge | La CLI écrit ses journaux JSON sur stdout, mêlés à ses messages | low | Exigé (« journaux sur stdout ») ; aucun script ne lit cette sortie | rejet (low) |
| 22 | verif | Les options proxy d'uvicorn de l'image ne sont vérifiées par aucun test | medium | `test_proxy.py` construit son propre middleware ; la fumée n'envoie pas `X-Forwarded-For` | patch |
| 23 | verif | Comportement HTTPS de Caddy (HSTS, `-Server`, redirection) vérifié seulement en syntaxe | medium | `caddy validate` ne fait passer aucune requête | defer |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm ci && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `docker build -f deploy/Dockerfile -t edt:local . && deploy/smoke-test.sh edt:local` -- passe.
- `docker run --rm -v "$PWD/deploy/Caddyfile:/etc/caddy/Caddyfile:ro" -e EDT_DOMAIN=exemple.fr caddy:2.11 caddy validate --config /etc/caddy/Caddyfile` -- valide.
