# Emploi du temps

Application de planification des emplois du temps : une SPA React (`app/`) qui affiche et saisit, un serveur Python FastAPI (`server/`) qui calcule, vérifie et exporte.

## Structure

- `server/` : paquet Python `edt` en architecture hexagonale (`domain`, `application`, `adapters/{db,solver,holidays,exports}`, `web`) ; `config.py` lit les variables `EDT_*`.
- `app/` : SPA React 19 + Vite 8 + TypeScript 7 + Tailwind 4.
- `i18n/fr.json` : catalogue unique des textes affichés (`app.*`) et des codes renvoyés par le serveur (`codes.<CODE>`).
- `.github/workflows/ci.yml` : CI (pytest, import-linter, oxlint, `tsc`, dérive du contrat d'API).

## Prérequis

- [uv](https://docs.astral.sh/uv/) (installe Python 3.14, cf. `server/.python-version`).
- Node ≥ 22.12 (la CI utilise Node 26, cf. `.nvmrc`).

## Démarrage en dev

Serveur (port 8000) :

```sh
cd server
uv sync
uv run uvicorn edt.web.app:app --reload --host 127.0.0.1 --port 8000
```

SPA (port 5173), dans un second terminal :

```sh
cd app
npm ci
npm run dev
```

Ouvrir http://localhost:5173 : Vite relaie `/api` vers uvicorn (aucun CORS). L'état du serveur s'affiche sur la page.

## Contrat d'API

Le schéma OpenAPI de FastAPI est la seule source des types. `app/src/api/schema.d.ts` est **généré, jamais édité à la main** :

```sh
npm --prefix app run gen:api
```

À relancer après toute modification d'une route ou d'un modèle ; la CI échoue si le fichier commité diffère du fichier régénéré. Tous les appels passent par le client `app/src/api/client.ts` (openapi-fetch).

## Vérifications locales (identiques à la CI)

```sh
(cd server && uv sync --locked && uv run pytest && uv run lint-imports)
(cd app && npm ci && npm run lint && npm run typecheck && npm run build)
npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts
```

## Codes et textes

Chaque code renvoyé par le serveur (MAJUSCULES_SNAKE) est déclaré une seule fois dans `server/src/edt/domain/codes.py` et doit avoir sa clé `codes.<CODE>` dans `i18n/fr.json` (vérifié par les tests). Les erreurs ont toutes la forme `{"code", "params", "details"}`.
