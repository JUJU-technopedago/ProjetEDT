# Emploi du temps

Application de planification des emplois du temps : une SPA React (`app/`) qui affiche et saisit, un serveur Python FastAPI (`server/`) qui calcule, vérifie et exporte.

## Structure

- `server/` : paquet Python `edt` en architecture hexagonale (`domain`, `application`, `adapters/{db,solver,holidays,exports}`, `web`) ; `config.py` lit les variables `EDT_*`.
- `app/` : SPA React 19 + Vite 8 + TypeScript 7 + Tailwind 4.
- `i18n/fr.json` : catalogue unique des textes affichés (`app.*`) et des codes renvoyés par le serveur (`codes.<CODE>`).
- `deploy/` : image (`Dockerfile`), composition de production (`compose.yaml` : `caddy` + `server` + `backup`), `Caddyfile`, `restore` (seul moyen de restaurer), test de fumée, test de restauration (`restore-test.sh` avec `compose.test.yaml` et MinIO) ; mise en ligne, sauvegarde et restauration dans [`deploy/README.md`](deploy/README.md).
- `.github/workflows/ci.yml` : CI (pytest, import-linter, oxlint, `tsc`, Vitest, dérive du contrat d'API, image + test de fumée + test de restauration, `caddy validate`) ; `release.yml` publie l'image multi-arch sur GHCR à chaque tag `vX.Y.Z`.

## Prérequis

- [uv](https://docs.astral.sh/uv/) (installe Python 3.14, cf. `server/.python-version`).
- Node ≥ 22.12 (la CI utilise Node 26, cf. `.nvmrc`).

## Démarrage en dev

Créer un compte (le mot de passe est demandé deux fois, sans écho ; un compte par personne) :

```sh
cd server
uv sync
uv run edt create-account --username julien
```

Le mot de passe doit compter au moins 12 caractères et ne pas figurer dans la liste des mots de passe courants (`server/src/edt/domain/common_passwords.txt`). Pour le remplacer (toutes les sessions sont alors fermées) : `uv run edt create-account --reset --username julien`. En script, `--password-stdin` lit le mot de passe sur l'entrée standard ; il n'est jamais accepté en argument.

Créer un établissement et y rattacher le compte (sinon l'application affiche « Aucun établissement ») :

```sh
uv run edt create-establishment "Alliance de Lyon"   # affiche l'identifiant (1)
uv run edt grant --username julien --establishment 1
uv run edt list-establishments                        # identifiant, nom, comptes rattachés
```

`uv run edt revoke --username julien --establishment 1` retire le rattachement. Toute table métier porte `establishment_id` (non nul, clé étrangère vers `establishment`) et toute route métier vit sous `/api/establishments/{establishment_id}/…` avec la dépendance `require_establishment` (`server/src/edt/web/establishments.py`) ; côté SPA, chaque page vit sous `/e/{id}/…`.

Serveur (port 8000) ; il applique les migrations au démarrage :

```sh
uv run uvicorn edt.web.app:app --reload --host 127.0.0.1 --port 8000
```

SPA (port 5173), dans un second terminal :

```sh
cd app
npm ci
npm run dev
```

Ouvrir http://localhost:5173 : Vite relaie `/api` vers uvicorn (aucun CORS). L'écran de connexion s'affiche, puis l'accueil (état du serveur, « Se déconnecter »). Le cookie de session est `Secure` : les navigateurs l'acceptent sur `http://localhost`, pas sur une autre adresse en HTTP.

## Configuration (`EDT_*`)

Variables lues une seule fois au démarrage par `server/src/edt/config.py` :

| Variable | Défaut | Rôle |
|---|---|---|
| `EDT_ENVIRONMENT` | `development` | `development` sert la documentation de l'API (`/api/docs`, `/api/openapi.json`) ; toute autre valeur la masque. |
| `EDT_DATABASE_PATH` | `data/edt.sqlite` | Fichier SQLite (WAL, clés étrangères), ignoré par Git. Un chemin relatif est résolu une fois pour toutes depuis le dossier courant (en dev, `server/data/edt.sqlite`) ; dans l'image : `/data/edt.sqlite`. Les copies avant migration vont dans `backups/` à côté. |
| `EDT_SESSION_TTL_HOURS` | `8` | Durée de session sans activité, en heures (expiration glissante). |
| `EDT_SPA_DIR` | *(absent)* | Dossier de la SPA compilée (`index.html`, `assets/`). Défini : le serveur la sert sur `/` avec repli sur `index.html` ; absent (dev) : rien hors `/api`, Vite sert la SPA. Dans l'image : `/app/spa`. |

Variables de `deploy/.env` (lues par Docker Compose, cf. `deploy/.env.example`) :

| Variable | Défaut | Rôle |
|---|---|---|
| `EDT_DOMAIN` | *(obligatoire)* | Nom de domaine public ; Caddy obtient son certificat Let's Encrypt. |
| `EDT_IMAGE_TAG` | `latest` | Version de l'image `ghcr.io/juju-technopedago/projetedt` ; poser la version précédente pour revenir en arrière. |
| `EDT_BACKUP_*` | | Sauvegarde quotidienne chiffrée vers un S3 situé dans l'UE (service `backup` ; lues à la demande par `get_backup_settings()`, `server` ne les exige pas) : `ENDPOINT_URL`, `REGION`, `BUCKET`, `PREFIX` (`edt/`), `ACCESS_KEY_ID`, `SECRET_ACCESS_KEY`, `RECIPIENT` (clé publique age), `HOUR` (`2`, UTC), `RETENTION_DAYS` (`30`). Détail dans [`deploy/README.md`](deploy/README.md#sauvegarde-et-restauration). |

## Base de données et authentification

- Le schéma n'évolue que par les migrations Alembic commitées (`server/src/edt/adapters/db/migrations/versions/`, embarquées dans le paquet), appliquées au démarrage du serveur et par `edt create-account`, `create-establishment`, `list-establishments`, `grant` et `revoke`. Nouvelle migration : `cd server && uv run alembic revision -m "..."`.
- Sauvegarde distante : `edt backup run` (immédiate), `edt backup daemon` (quotidienne), `edt backup list`, `edt backup keygen` (paire de clés age), `edt backup restore` (appelée par `deploy/restore`, seul moyen de restaurer). Copie cohérente chiffrée (age : seule la clé publique est sur le serveur) envoyée vers S3 ; `boto3` seulement dans `adapters/storage`, `pyrage` seulement dans `adapters/crypto` (import-linter).
- Avant toute migration d'une base existante, une copie cohérente (API `backup` de SQLite) est écrite dans `backups/pre-migration-<révision>-<horodatage UTC>.sqlite` à côté de la base ; les 10 plus récentes sont gardées. Si la copie échoue, rien n'est migré et le serveur s'arrête.
- Journaux : JSON sur la sortie standard, une ligne par événement (`ts`, `level`, `logger`, `event`, champs) ; le journal d'accès (méthode, chemin sans chaîne de requête, statut, durée) remplace celui d'uvicorn.
- Seule `POST /api/auth/login` est publique ; toute autre route `/api/*` exige le cookie `edt_session` (`HttpOnly; Secure; SameSite=Strict`) et renvoie `401 NON_AUTHENTIFIE` ou `401 SESSION_EXPIREE` sinon. Chaque réponse authentifiée porte l'échéance dans `X-Session-Expires-At`.
- 5 échecs de connexion en 15 minutes bloquent la connexion 15 minutes (`429 TROP_DE_TENTATIVES`).
- Les requêtes `POST`, `PUT`, `PATCH`, `DELETE` venant d'une autre origine sont refusées (`403 ORIGINE_REFUSEE`).

## Contrat d'API

Le schéma OpenAPI de FastAPI est la seule source des types. `app/src/api/schema.d.ts` est **généré, jamais édité à la main** :

```sh
npm --prefix app run gen:api
```

À relancer après toute modification d'une route ou d'un modèle ; la CI échoue si le fichier commité diffère du fichier régénéré. Tous les appels passent par le client `app/src/api/client.ts` (openapi-fetch).

## Vérifications locales (identiques à la CI)

```sh
(cd server && uv sync --locked && uv run pytest && uv run lint-imports)
(cd app && npm ci && npm run lint && npm run typecheck && npm test && npm run build)
npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts
docker build -f deploy/Dockerfile -t edt:local . && deploy/smoke-test.sh edt:local && deploy/restore-test.sh edt:local
```

## Codes et textes

Chaque code renvoyé par le serveur (MAJUSCULES_SNAKE) est déclaré une seule fois dans `server/src/edt/domain/codes.py` et doit avoir sa clé `codes.<CODE>` dans `i18n/fr.json` (vérifié par les tests). Les erreurs ont toutes la forme `{"code", "params", "details"}`.
