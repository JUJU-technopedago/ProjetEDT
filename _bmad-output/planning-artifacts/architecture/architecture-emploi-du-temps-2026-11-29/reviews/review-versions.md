# Revue des versions et compatibilités — spine « emploi du temps »

- **Date :** 2026-11-29
- **Objet :** `ARCHITECTURE-SPINE.md` (section Stack, AD-2, AD-3, AD-9, AD-12, AD-13, AD-15) et les entrées `(version)` du `.memlog.md`
- **Méthode :** interrogation directe des registres le jour même (API JSON PyPI, registre npm avec `dist-tags`, `peerDependencies` et `engines`, Docker Hub), appels réels aux API de jours fériés, endoflife.date, documentation Oracle et WeasyPrint, recherche web. La spine n'a pas été modifiée.

## Verdict

La pile est globalement réelle et cohérente, et la plupart des versions ont bien été vérifiées. Il y a toutefois **un bloquant** : openapi-typescript 7 ne fonctionne pas avec TypeScript 7, ce qui casse AD-3 tel qu'il est écrit. Il y a aussi **deux décisions fondées sur des prémisses fausses ou périmées** : Python 3.13 n'est pas imposé par OR-Tools, et TanStack Table v9 n'est pas en bêta. Enfin, **Nager.Date v4** est mal décrit (hôte, chemin et schéma ont changé). Les autres écarts sont des retards de version mineurs.

## Constats par gravité

### BLOQUANT — B1. openapi-typescript 7 est incompatible avec TypeScript 7 (AD-3)

- **Faits vérifiés (registre npm) :**
  - `openapi-typescript@7.13.0` est la dernière version (11/02/2026), avec `peerDependencies: { typescript: "^5.x" }`. Le générateur construit sa sortie avec l'API `ts.factory`.
  - `typescript@7.0.2`, la version du projet (`~7.0.2` dans `app/package.json`), est le compilateur natif en Go. Son point d'entrée `"."` n'exporte que `./lib/version.cjs`. L'API AST n'existe que sous `typescript/unstable/ast/factory`, et `ts.factory` n'existe plus.
- **Conséquences :**
  - `npm install` signale un conflit de dépendance pair (ERESOLVE).
  - Le générateur ne peut pas importer le compilateur.
  - Le contrôle CI d'AD-3 (régénérer `schema.d.ts` puis comparer) ne peut pas tourner tel qu'il est décrit.
- **Non trouvé :** aucune annonce de prise en charge de TS 7 par openapi-typescript. Le dépôt n'a rien publié depuis février 2026.
- **Correctif possible, au choix :**
  1. Exécuter le générateur dans un environnement isolé qui embarque TypeScript 5 ou 6, par exemple `npx -p openapi-typescript@7 -p typescript@5 openapi-typescript …`, ou un petit `tools/codegen/package.json` séparé. Le paquet `@typescript/typescript6@6.0.2` (API JS de TS 6) existe aussi, mais il faudrait un alias de résolution. La SPA garde TS 7 pour `tsc -b`.
  2. Changer de générateur (`@hey-api/openapi-ts`, orval) après avoir vérifié qu'il prend en charge TS 7.
- **À inscrire dans AD-3 :** l'outil exact, la version de TypeScript utilisée pour la génération, et la commande CI. openapi-fetch 0.17.0 (types seulement, sans dépendance paire) ne pose pas de problème.

### MAJEUR — M1. Le choix de Python 3.13 repose sur une prémisse fausse

- **Ce que dit le memlog :** « wheels Py 3.9-3.13 », « Python 3.13 (limite des wheels ortools 9.15) ».
- **Ce que montre PyPI :** `ortools 9.15.6755` (14/01/2026, toujours la dernière version) publie des wheels **cp39 à cp314**, dont `cp313` et `cp314` en `manylinux_2_26_aarch64.manylinux_2_28_aarch64` et en `x86_64`.
- **Cycle de vie (endoflife.date) :** Python 3.13 n'a plus que des correctifs de sécurité depuis le 01/10/2026. Python 3.14 reçoit des correctifs jusqu'au 01/10/2027. Python 3.15 est sorti le 09/10/2026, mais OR-Tools 9.15 ne publie pas de wheel cp315.
- **Correctif :** passer à **Python 3.14**. C'est la version la plus récente que couvrent les wheels OR-Tools. FastAPI, SQLAlchemy, import-linter, Pillow, cffi et argon2 ont tous des wheels aarch64 pour cp314. Corriger aussi l'entrée du memlog. 3.13 reste possible, mais il faut le justifier autrement.

### MAJEUR — M2. TanStack Table : v9 est stable et v8 n'est plus maintenu

- **Ce que dit le memlog :** « v9 en bêta, statut incertain ».
- **Ce que montre npm :**
  - `@tanstack/react-table` est en `latest = 9.3.1` (12/10/2026). La 9.0.0 est sortie le 04/08/2026.
  - La dernière v8 est `8.21.3`, du 14/04/2025. Elle reste compatible avec React 19 (`react >= 16.8`), mais n'a reçu aucune publication depuis 19 mois.
- **Correctif :** décider explicitement. Soit **v9** (nouveau projet, aucune dette de migration, donc recommandé), soit v8.21 figée avec une justification. La v8 ne fonctionne pas bien avec React Compiler (`useReactTable`), ce qui ne gêne pas tant que le compilateur reste inactif. Mettre la ligne Stack à jour.

### MAJEUR — M3. Nager.Date v4 : disponible et gratuit, mais l'hôte, le chemin et le schéma ont changé (AD-12)

- **Tests réels du 29/11/2026 :**
  - `https://date.nager.at/api/v4/PublicHolidays/2027/DE` → **404**. Le chemin de la v3 n'existe pas en v4.
  - `https://nagerholidays.com/api/v4/Holidays/DE/2027` → **200**, sans clé. `date.nager.at/api/v4/Holidays/DE/2027` répond aussi, et `date.nager.at/Api` redirige (301) vers `nagerholidays.com`. L'en-tête renvoie `api-supported-versions: 1.0, 4.0`.
  - Dans le chemin v4, l'ordre est **pays puis année**, l'inverse de la v3.
  - Le schéma de réponse change : `nationalHoliday`, `subdivisionCodes`, `holidayTypes`, et il n'y a plus de `localName`. Les noms sont en anglais.
  - La v3 répond encore. La date de fin du 31/01/2027 est confirmée par le README GitHub de Nager.Date, et une v5 est en développement.
- **Non confirmé :** les conditions d'utilisation du service hébergé (usage commercial, licence des données). La page annonce « no rate limits », mais ne donne ni tarif ni CGU.
- **Correctif :**
  - Dans AD-12 ou dans la story FR-3, fixer l'URL de base `https://nagerholidays.com/api/v4`, le chemin `Holidays/{country}/{year}` et la correspondance des champs.
  - Prévoir le filtrage par `subdivisionCodes` (fériés régionaux) et l'affichage d'un nom localisé, puisque `localName` disparaît.
  - Lire les CGU avant la mise en production.

### MINEUR — m1. Versions en retard dans la section Stack

| Élément | Spine | Constaté le 29/11/2026 | Action |
| --- | --- | --- | --- |
| FastAPI | 0.163 | **0.165.0** (18/11/2026), Python ≥ 3.11 | Mettre à jour, ou écrire « 0.x figée par uv.lock » (FastAPI change souvent). |
| XlsxWriter | 3.2 | **3.3.4** (22/11/2026). Le memlog cite 3.2.9 de sept. 2025, ce qui est périmé. | Passer à 3.3. |
| SQLAlchemy | 2.1 | 2.1.9 (16/11/2026) | Correct. |
| Alembic | non confirmé | **1.20.1** (22/10/2026), Python ≥ 3.10 | Peut maintenant être indiqué. |
| Babel (Python) | courante | 2.19.0 (24/11/2026) | Correct. Préciser « Babel (paquet PyPI `babel`) » pour ne pas confondre avec Babel JS. |
| import-linter | courante | 2.17 (18/11/2026), Python ≥ 3.11, actif | Correct. |
| uv | courante | 0.13.10 (24/11/2026) | Correct. |
| WeasyPrint | 70 | 70.0, publiée le **08/09/2026** (le memlog dit oct.) | Version correcte, date à corriger. |
| Argon2id | (non versionné) | argon2-cffi 25.1.0, bindings aarch64 abi3 | Correct. |
| Node.js | 24 LTS | Node 24 n'a plus que la **maintenance** depuis le 20/10/2026 (fin de vie 30/04/2028). **Node 26** est la LTS active depuis le 28/10/2026. | Recommander Node 26 LTS. React Router 8 exige ≥ 22.22, Vite 8 exige ^20.19 \|\| ≥ 22.12 : les deux versions conviennent. |
| React | 19.3 | 19.3.1 (14/10/2026), comme dans le projet | Correct. |
| Vite | 8.4 | 8.4.0 (26/11/2026) | Correct. `@vitejs/plugin-react@6.3.0` exige Vite ^8. |
| TypeScript | 7.0 | 7.0.2 (latest). 7.1 est en bêta. | Correct, voir B1. |
| Tailwind / `@tailwindcss/vite` | 4 | 4.3.5, avec une dépendance paire `vite ^8` acceptée | Correct. |
| shadcn CLI | courante | 4.23.1, Node ≥ 20.18.1 | Correct. |
| React Router | 8 | **8.5.3** (24/11/2026), pairs `react` et `react-dom` ≥ 19.2.7, Node ≥ 22.22 | Compatible avec React 19.3.1. Voir m2. |
| TanStack Query / Virtual | 5 / 3 | 5.108.4 (React ^18 \|\| ^19) / 3.14.29 | Correct. |
| openapi-typescript / openapi-fetch | 7 / 0.17 | 7.13.0 / 0.17.0 | Les versions existent, voir B1. |
| Caddy | 2.11 | **2.11.9**. Les images officielles `caddy:2.11` existent en amd64 et arm64 (Docker Hub, 23/11/2026). | Correct. |
| SQLite | celle de l'image | `python:3.13-slim` / `3.14-slim` sont des images Debian trixie multi-architecture (amd64, arm64) | Correct. |

### MINEUR — m2. « React Router en mode bibliothèque » n'est pas un terme officiel

Depuis la v7, et encore en v8, la documentation parle de trois modes : **Declarative**, **Data** et **Framework**. La v8 a supprimé `react-router-dom`. En mode Data, il faut importer `RouterProvider` depuis `react-router/dom`, et le middleware est toujours actif.

- **Correctif :** écrire « React Router 8, mode **Data** (`createBrowserRouter` + `RouterProvider`), sans SSR, paquet `react-router` uniquement », ou bien « mode Declarative ». Sinon, deux agents pourraient choisir deux modes différents.

### MINEUR — m3. WeasyPrint et OR-Tools dans l'image Docker arm64 : compatibles, sous conditions à inscrire

- **WeasyPrint 70.0 :**
  - C'est une wheel pure (`py3-none-any`) qui demande Python ≥ 3.10 et **Pango ≥ 1.44**.
  - Ses dépendances natives (Pillow 13, cffi 2.1, brotli) ont des wheels `manylinux aarch64` pour cp313 et cp314.
  - Sous Debian, il faut installer `libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`. Debian trixie fournit Pango 1.56.
  - Il n'existe pas d'image Docker officielle de WeasyPrint.
- **OR-Tools 9.15 :**
  - Les wheels aarch64 sont `manylinux_2_28` uniquement : il faut glibc ≥ 2.28.
  - Il n'y a **aucune wheel musllinux**, donc **Alpine est exclu**.
- **Correctif :** inscrire dans AD-15 « image de base `python:3.14-slim` (Debian, glibc) ; Alpine interdit ; paquets apt Pango et HarfBuzz requis ». Ajouter à la CI une génération et un rendu PDF de test sur arm64 (QEMU, ou un runner `ubuntu-24.04-arm`).

### MINEUR — m4. Oracle Always Free : limites confirmées, exemption de récupération non confirmée

- **Confirmé par la documentation Oracle :**
  - A1 Flex = 1 500 OCPU-heures et 9 000 Go-heures par mois, soit **2 OCPU / 12 Go**.
  - Les instances doivent être dans la **région d'origine**.
  - Une instance est récupérée si elle est inactive pendant 7 jours : CPU p95 < 20 %, réseau < 20 %, mémoire < 20 % pour A1.
- **Non confirmé par une source officielle :** que le passage en paiement à l'usage empêche la récupération. Cette pratique est répandue dans la communauté, mais la page officielle ne parle que d'« Always Free instances ».
- **Constaté :** des forums signalent un manque de capacité A1 durable (« out of host capacity ») à Francfort et Amsterdam. Rien de précis n'a été trouvé pour Paris ou Marseille.
- **Correctif :**
  - Garder le plan B (VPS UE) comme option à part entière.
  - Choisir la région d'origine **à la création du compte**, car elle est définitive.
  - Mesurer la NFR de performance (< 2 min) sur **2 OCPU ARM**, ce qui limite le nombre de workers CP-SAT (lien avec le point Deferred « réglage fin du solveur »).

### INFO — i1. calendrier.api.gouv.fr est en ligne

`GET https://calendrier.api.gouv.fr/jours-feries/metropole/2027.json` → 200, JSON `{date: nom}`.

- **Correctif mineur :** l'API demande une **zone** (`metropole`, `alsace-moselle`, `guadeloupe`, etc.). AD-12 ne parle que de « FR ». Il faut préciser comment la zone est choisie : un paramètre de l'établissement, `metropole` par défaut.

## Ce qui est confirmé sans réserve

- OR-Tools 9.15 en linux/arm64 avec Python 3.13 (et 3.14).
- React Router 8 avec React 19.3.1.
- TanStack Table v8 avec React 19 (techniquement).
- Les dépendances paires Vite 8, plugin-react 6 et Tailwind 4.
- Caddy 2.11 en arm64.
- import-linter et Babel (Python) actifs.
- WeasyPrint 70 sous Debian arm64.
- calendrier.api.gouv.fr en ligne.
- Nager.Date v4 disponible sans clé.
- Les limites d'Oracle Always Free.

## Sources

- PyPI JSON : `https://pypi.org/pypi/{ortools,fastapi,sqlalchemy,alembic,xlsxwriter,weasyprint,babel,import-linter,uv,argon2-cffi,pillow,cffi}/json`
- Registre npm : `https://registry.npmjs.org/{react,react-router,vite,typescript,openapi-typescript,openapi-fetch,@tanstack/react-table,…}`
- Docker Hub : `library/caddy`, `library/python` (tags)
- [endoflife.date Python](https://endoflife.date/python) · [endoflife.date Node.js](https://endoflife.date/nodejs)
- [Nager.Date (GitHub, tableau de fin de vie des API)](https://github.com/nager/Nager.Date) · [nagerholidays.com/Api](https://nagerholidays.com/Api) · [omnical/nager (Packagist)](https://packagist.org/packages/omnical/nager)
- [Oracle — Always Free Resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) · [InfoQ, limites du free tier, 07/2026](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/) · [Forum OCI ARM](https://community.oracle.com/customerconnect/categories/oci-arm-compute)
- [WeasyPrint — First steps](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html)
- [React Router 8 — modes](https://app.unpkg.com/react-router@8.5.0/files/docs/start/modes.md) · [Guide de migration v7 → v8](https://reactrouter.com/8.2.0/upgrading/v7.md)
- [Annonce TypeScript 7.0 bêta](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0-beta) · [Ruptures de l'outillage avec TS 7 (DEV)](https://dev.to/dev_encyclopedia/why-your-typescript-7-upgrade-broke-eslint-ts-jest-and-ts-morph-385k)
- Appels directs : `calendrier.api.gouv.fr/jours-feries/metropole/2027.json`, `nagerholidays.com/api/v4/Holidays/DE/2027`, `date.nager.at/api/v3/PublicHolidays/2027/DE`
