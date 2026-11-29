---
title: 'Story 1.1 : Initialiser le dépôt, le squelette et la CI'
type: 'chore'
created: '2026-11-29'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'b7527235877c1ee04637c63ae36910d4a026b1a4' # arbre Git de l'état de départ (aucun commit encore) : git diff b7527235877c1ee04637c63ae36910d4a026b1a4
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Le projet n'a ni dépôt Git propre, ni serveur, ni contrôle automatique : la SPA est encore la démo Vite, et aucune règle d'architecture (AD-2, AD-3, AD-9) n'est vérifiée.

**Approach:** Faire de `bmad project` la racine d'un dépôt Git dédié (déjà initialisé sur `main`, décision de Julien), remplacer la démo par une SPA minimale, créer le paquet serveur `edt` en hexagonal avec `GET /api/health`, et poser une CI GitHub Actions qui fait respecter AD-2, AD-3 et AD-9.

## Boundaries & Constraints

**Always:** versions de la Stack (Python 3.14, FastAPI 0.165, import-linter 2.17, uv ; React 19.3, Vite 8.4, TypeScript 7.0, Tailwind 4, openapi-typescript 7.13 + TypeScript 5 isolé, openapi-fetch 0.17) ; textes utilisateur uniquement via `i18n/fr.json` ; JSON `snake_case` ; erreurs `{code, params, details}` ; proxy Vite `/api` → uvicorn, jamais de CORS ; le dépôt parent `C:\Users\User` n'est jamais modifié.

**Never:** authentification, base de données, Alembic, shadcn, React Router, TanStack Query, Docker (stories 1.2 à 1.5) ; aucun `schema.d.ts` édité à la main ; aucun secret ni `.claude/settings.local.json` commité.

**Décisions de Julien (2026-11-29) :**
- Dépôt distant : `origin` = `https://github.com/JUJU-technopedago/ProjetEDT.git` (créé par Julien, vide). Les commandes de la CI sont d'abord vérifiées en local ; en fin de story, après revue et avec un nouvel accord de Julien, `main` est poussée et la CI GitHub est suivie jusqu'au vert.
- Les restes de la racine sont supprimés : `package.json`, `package-lock.json`, `node_modules/` et les dossiers vides `Enter/`, `kaneo/`, `src/`, `docs/`. La SPA vit seulement dans `app/`.
- La spécification reste en un seul bloc malgré ses ~2 000 tokens.

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Santé | `GET /api/health` | `200 {"status": "ok"}` | — |
| Route inconnue | `GET /api/inconnue` | `404 {"code": "RESSOURCE_INTROUVABLE", "params": {}, "details": []}` | — |
| Requête invalide | corps non conforme sur une route typée | `422 {"code": "REQUETE_INVALIDE", ...}` | — |
| Domaine impur | `domain/` importe `fastapi` ou tout module hors bibliothèque standard | pytest et/ou import-linter échouent | message nommant le module |
| Code sans texte | code ajouté à `domain/codes.py` sans clé `codes.<CODE>` dans `fr.json` | test CI en échec, code nommé | — |
| Contrat dérivé | route modifiée sans régénérer `schema.d.ts` | job CI « contrat » en échec (`git diff --exit-code`) | — |

</frozen-after-approval>

## Code Map

- `app/` -- démo Vite actuelle : garder `package.json` (le renommer `emploi-du-temps-app`), `tsconfig*.json`, `vite.config.ts`, `index.html` ; supprimer `src/App.css`, `src/assets/`, `public/icons.svg`, le contenu démo d'`App.tsx`/`index.css`.
- `app/package.json` -- scripts `dev`, `build` (`tsc -b && vite build`), `lint` (oxlint) déjà présents ; ajouter `typecheck` et `gen:api`.
- `_bmad/render/` -- cache généré par BMAD, à ignorer.
- `.claude/skills/`, `_bmad/`, `_bmad-output/` -- installés ou produits par BMAD : commités (historique de la planification).
- Machine locale : Node 22.23 (Vite 8 accepte ≥ 22.12) ; la CI utilise Node 26 via `.nvmrc`. Python 3.14 géré par uv. `gh` non connecté.

## Tasks & Acceptance

**Execution:**
- [x] racine -- supprimer `package.json`, `package-lock.json`, `node_modules/`, `Enter/`, `kaneo/`, `src/`, `docs/` (décision de Julien).
- [x] `.gitignore`, `.gitattributes` -- exclure `.env*`, `*.sqlite*`, `*.db`, `node_modules/`, `dist/`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `_bmad/render/`, `.claude/settings.local.json` ; fins de ligne LF -- AC 1.
- [x] `.nvmrc`, `server/.python-version` -- `26` et `3.14`.
- [x] `i18n/fr.json` -- `{"app": {...}, "codes": {"REQUETE_INVALIDE": ..., "RESSOURCE_INTROUVABLE": ..., "ERREUR_INTERNE": ...}}`.
- [x] `server/pyproject.toml`, `server/uv.lock` -- paquet `edt` (layout `src/`), dépendances `fastapi~=0.165`, `uvicorn` ; dev : `pytest`, `httpx`, `import-linter~=2.17` ; contrats import-linter (couches `web` → `application` → `domain`, `adapters` → `domain` ; `fastapi` interdit hors `web`, `sqlalchemy` hors `adapters.db`, `ortools` hors `adapters.solver`).
- [x] `server/src/edt/{domain,application,adapters/{db,solver,holidays,exports},web}/__init__.py`, `config.py` -- squelette ; `config.py` lit les `EDT_*` une seule fois.
- [x] `server/src/edt/domain/codes.py` -- registre des codes (MAJUSCULES_SNAKE), source unique.
- [x] `server/src/edt/web/app.py` -- application FastAPI, routeur `/api`, `GET /api/health`, gestionnaires d'erreurs `{code, params, details}` ; `server/src/edt/web/openapi.py` écrit le schéma OpenAPI sur stdout.
- [x] `server/tests/` -- santé, erreurs 404/422, `domain/` sans import hors bibliothèque standard (AST + `sys.stdlib_module_names`), chaque code du registre présent dans `i18n/fr.json`.
- [x] `app/src/` -- `main.tsx`, `App.tsx` minimal (titre depuis le catalogue, état de `/api/health` via le client), `index.css` avec Tailwind 4 ; `app/src/api/client.ts` (openapi-fetch) et `schema.d.ts` généré.
- [x] `app/vite.config.ts` -- `@tailwindcss/vite`, proxy `/api` → `http://127.0.0.1:8000`, accès à `../i18n`.
- [x] `.github/workflows/ci.yml` -- sur push et pull_request : job serveur (setup-uv, `uv sync --locked`, pytest, `lint-imports`), job SPA (Node depuis `.nvmrc`, `npm ci`, oxlint, `tsc`), job contrat (régénération puis `git diff --exit-code app/src/api/schema.d.ts`).
- [x] `README.md` -- démarrage en dev (serveur, SPA, régénération du contrat).

**Acceptance Criteria:**
- Given le dépôt dédié, when `git rev-parse --show-toplevel` est lancé dans le projet, then il renvoie `bmad project`, et `git -C C:\Users\User status` ne montre aucun fichier modifié par cette story.
- Given `uv run uvicorn` et `npm run dev`, when on ouvre la SPA, then elle s'affiche avec l'état de santé du serveur obtenu par le proxy, sans en-tête CORS.
- Given un clone propre, when les commandes de la CI sont exécutées, then toutes passent.

## Design Notes

Le registre de codes démarre avec les trois codes d'erreur génériques nécessaires au format d'erreur. Le test « domaine pur » complète import-linter, qui ne sait pas exprimer « bibliothèque standard seulement ». `GET /api/health` sera protégé ou laissé public par la story 1.2.

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm ci && npm run lint && npm run typecheck && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.

## Implementation Notes

- import-linter : `include_external_packages = true` est requis pour interdire `fastapi`/`sqlalchemy`/`ortools` ; contrats supplémentaires : `domain`/`application` n'importent pas `adapters`, `adapters` n'importe ni `web` ni `application`.
- `gen:api` écrit le schéma intermédiaire dans `server/openapi.json` (ignoré par Git), puis lance `npx -p openapi-typescript@7.13.0 -p typescript@5.9.3` (versions exactes pour un résultat stable).
- Le routeur `/api` déclare `ErrorResponse` pour 404/422/500 : le contrat généré décrit le format `{code, params, details}`. Les 405 et autres 4xx renvoient aussi ce format (`REQUETE_INVALIDE`).
- Proxy Vite avec `server.cors: false` ; `server.fs.allow` ouvre `../i18n`. Catalogue lu côté SPA via `app/src/i18n.ts` (`t('a.b')`, paramètres `{nom}`).
- Vérifié sur un export propre de l'index (`git checkout-index`) : les trois lignes de Verification passent ; dérive du contrat et code sans texte font bien échouer la CI.

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | edge | `config.py` : défaut de `environment` faux avec `slots=True` | medium | Vérifié : `get_settings().environment` vaut `<member 'environment' ...>` | patch |
| 2 | blind, edge, verif | Le gestionnaire HTTP perd `exc.headers` (405 sans `Allow`) | medium | Vérifié : `POST /api/health` → 405 sans `Allow` | patch |
| 3 | verif, blind | Test 405 : ne vérifie que les clés, pas le code | medium | Le test compare `set(keys)` seulement | patch |
| 4 | verif | Test « pas de CORS » sans en-tête `Origin` : aveugle | medium | CORSMiddleware n'agit qu'avec `Origin` ; aucun test n'en envoie | patch |
| 5 | blind | README « Vérifications locales » : `cd app` échoue après `cd server` | low | Les trois lignes s'enchaînent dans le même shell | patch |
| 6 | edge | Job contrat : `git diff` ignore un `schema.d.ts` non suivi | low | `git diff` ne voit pas les fichiers non suivis ; correction d'une ligne | patch |
| 7 | blind | ` : ` codé en dur dans `App.tsx` hors catalogue | low | Contraire à « textes via `fr.json` » ; correction directe | patch |
| 8 | blind, edge | Clés `codes.*` orphelines non détectées | low | Test à sens unique ; une assertion suffit | patch |
| 9 | verif | Clés `app.*` de la SPA jamais vérifiées | medium | Aucun test côté SPA ; `t()` renvoie la clé | defer |
| 10 | blind | Contrats import-linter `ortools`/`sqlalchemy` listés à la main : un nouveau paquet échappe | medium | Un `edt.adapters.x` futur n'est pas couvert | defer |
| 11 | blind | Exception non gérée journalisée deux fois | low | Vérifié : Starlette relance après le gestionnaire ; à revoir avec les journaux JSON (1.4) | rejet (low) |
| 12 | edge | 5xx HTTPException non journalisée / statut < 400 | low | Aucune route ne lève ces cas | rejet (low) |
| 13 | edge | `t()` et clés du prototype (`constructor`, `__proto__`) | low | Clés internes, jamais saisies par l'utilisateur | rejet (low) |
| 14 | blind, edge | Santé sans délai d'expiration ni nouvelle tentative | low | Page provisoire remplacée en 1.3 | rejet (low) |
| 15 | blind | `gen:api` via `npx` hors lockfile | false | Imposé par AD-3 (TypeScript 5 isolé), versions exactes figées | rejet |
| 16 | blind | Titre en double (`index.html` et `main.tsx`) | low | Les deux viennent du même texte ; sans effet | rejet (low) |
| 17 | blind | CI Node 26 seulement, `engines` ≥ 22.12 | low | Choix de la spec (local 22, CI 26) | rejet (low) |
| 18 | blind | CI lancée deux fois sur une PR interne | low | Le critère exige la CI sur toute branche poussée | rejet (low) |
| 19 | blind | `config.py` inutilisé, `/api/docs` toujours exposé | low | Squelette ; exposition tranchée en 1.2 (Design Notes) | rejet (low) |
| 20 | blind | 422 : `msg`, `ctx` supprimés ; 4xx tous `REQUETE_INVALIDE` | low | Codes dédiés ajoutés avec 1.2 (401) et 4.2 (409) | rejet (low) |
| 21 | blind | `pydantic` non interdit dans `application` | false | AD-2 n'interdit que fastapi, sqlalchemy, ortools ; le domaine est couvert par le test de pureté | rejet |
| 22 | edge | Test de pureté : niveau relatif trop profond ; `codes` non objet | low | Cas impossibles dans le code actuel | rejet (low) |
| 23 | blind | `!.env.example` sans fichier ; pas de déploiement documenté | false | Aucun effet ; déploiement = story 1.4 | rejet |
