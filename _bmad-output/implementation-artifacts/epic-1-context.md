# Epic 1 Context: Accéder à l'application en ligne

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Le Responsable planning se connecte à son compte unique sur une adresse HTTPS et retrouve la coquille de l'application (barre latérale, deux entrées) ; ses données sont sauvegardées chaque jour hors du serveur, dans l'UE. Cet epic pose aussi tout le socle technique sur lequel les epics suivants s'appuient : dépôt Git dédié, CI qui fait respecter l'architecture, structure hexagonale du serveur, contrat d'API généré, catalogue de textes unique, jetons visuels, déploiement par image et sauvegarde restaurable.

## Stories

- Story 1.1 : Initialiser le dépôt, le squelette et la CI
- Story 1.2 : Se connecter avec le compte unique
- Story 1.3 : Coquille de l'application et fondations visuelles
- Story 1.4 : Mettre l'application en ligne en HTTPS
- Story 1.5 : Sauvegarder chaque jour et savoir restaurer

## Requirements & Constraints

- **Accès :** un seul compte (identifiant + mot de passe), sans gestion d'utilisateurs ni rôles. Mot de passe jamais en clair, haché par un algorithme reconnu (Argon2id).
- **Plateforme :** application web sur ordinateur (Chrome, Edge, Firefox récents), cible ≥ 1280 px ; ni tablette ni mobile.
- **Langue :** interface en français, mais toutes les chaînes passent par des clés de traduction ; dates et heures mises en forme par `Intl` (24 h, semaine au lundi) ; libellés extensibles de 30 % sans largeur fixe.
- **Sécurité transport :** tout en HTTPS, certificat gratuit renouvelé automatiquement.
- **Données :** hébergées dans l'UE ; journaux sans aucun nom de professeur (identifiants seulement).
- **Durabilité :** sauvegarde au moins quotidienne, aucune perte de configuration ; restauration testée.
- **Disponibilité et coût :** une interruption ponctuelle est acceptable, sans astreinte ; budget d'hébergement modeste (un seul utilisateur).
- **Accessibilité WCAG 2.2 AA :** ordre de tabulation = ordre de lecture, `Échap` ferme l'élément du dessus et rend le focus, lisible à 200 % de zoom, états lus en texte, zones `aria-live`.

## Technical Decisions

- **Deux unités :** la SPA (`app/`) ne fait qu'afficher et saisir ; tout calcul, vérification et export a lieu dans le serveur Python (`server/`). La démo kanban actuelle de `app/` est remplacée ; `server/` est créé de zéro.
- **Dépôt :** `bmad project` devient la racine d'un nouveau dépôt Git (le dépôt actuel a pour racine `C:\Users\User` et ne doit pas être modifié). `.gitignore` exclut `.env`, les bases SQLite, `node_modules`, les artefacts de build.
- **Structure :** `server/src/edt/{domain,application,adapters/{db,solver,holidays,exports},web}/` + `config.py`, `server/migrations/`, `server/tests/` ; `app/src/{api,components/ui,features}` ; `i18n/fr.json` à la racine ; `deploy/` (compose.yaml, Caddyfile, Dockerfile, backup/, restore) ; `.github/workflows/`.
- **Stack figée :** Python 3.14, FastAPI 0.165, SQLAlchemy 2.1, Alembic 1.20, import-linter 2.17, Babel 2.19, uv ; Node 26, React 19.3, Vite 8.4, TypeScript 7.0, Tailwind 4 (`@tailwindcss/vite`), shadcn/ui, React Router 8 (mode déclaratif), TanStack Query 5, openapi-typescript 7.13 / openapi-fetch 0.17 ; Caddy 2.11, Docker Compose v2.
- **Hexagonal, contrôlé en CI :** `domain/` n'importe que la bibliothèque standard ; `sqlalchemy` seulement dans `adapters/db`, `ortools` seulement dans `adapters/solver`, `fastapi` seulement dans `web/`.
- **Contrat d'API :** l'OpenAPI de FastAPI est la seule source des types. `app/src/api/schema.d.ts` est généré par openapi-typescript 7 avec un TypeScript 5 isolé (`npx -p openapi-typescript@7 -p typescript@5 …`), jamais édité à la main ; la CI échoue s'il diffère. Tous les appels passent par openapi-fetch, et toute donnée serveur par TanStack Query (pas de store global). Filtres, tri et onglet ouvert vivent dans l'URL.
- **Codes et catalogue :** le serveur renvoie des `{code, params}` ; codes en MAJUSCULES_SNAKE déclarés une seule fois dans `domain/codes.py` ; textes dans `i18n/fr.json` (paramètres `{nom}`, pluriels `_one`/`_other`, suffixes `_date`, `_minute`, `_minutes`, `_pct`). Test CI : chaque code du registre a sa clé.
- **Temps :** heure locale sans fuseau ; dates ISO ; heures et durées en minutes entières ; jours ISO (1 = lundi) ; seuls les horodatages techniques en UTC.
- **API :** `/api/<ressources>` REST, JSON `snake_case` sans conversion, erreurs `{code, params, details}` (422 règle, 409 conflit, 401 session). Code en anglais selon le glossaire. Configuration par variables `EDT_*`, lues une seule fois dans `config.py`. Journaux JSON sur stdout, une ligne par événement.
- **Authentification :** compte créé par `edt create-account` (Argon2id), réinitialisé par `--reset`. Session en base (table `auth_session`), identifiant aléatoire en cookie `HttpOnly; Secure; SameSite=Strict`, expiration glissante (chaque réponse authentifiée donne l'échéance). Tentatives de connexion limitées. Toutes les routes `/api/*` protégées par une dépendance au routeur racine, sauf `/api/auth/login` ; session expirée → `401 SESSION_EXPIREE` ; retour après connexion limité aux chemins internes (pas de redirection ouverte).
- **Persistance :** un seul fichier SQLite (WAL, clés étrangères) ; schéma modifié uniquement par migrations Alembic commitées, qui ne reviennent jamais en arrière ; sauvegarde automatique avant migration au démarrage.
- **Déploiement :** `deploy/compose.yaml` avec `caddy` (Let's Encrypt pour `EDT_DOMAIN`, reverse proxy), `server` (FastAPI, un seul worker uvicorn, SPA compilée sur `/`, API sur `/api`), `backup`. SQLite sur un volume nommé ; `.env` jamais commité. Image `python:3.14-slim` multi-arch (arm64, amd64), publiée sur GHCR par tag de version ; mise à jour par `docker compose pull && docker compose up -d` ; retour arrière par le tag précédent puis restauration si migration. En dev, proxy Vite `/api` → uvicorn, jamais de CORS. Cible : Oracle Cloud Always Free UE (ARM), plan B un VPS Linux UE.
- **Sauvegarde :** copie cohérente par l'API `backup` de SQLite, chiffrée, envoyée vers un S3 compatible situé dans l'UE (`EDT_BACKUP_*`), rétention 30 jours ; `deploy/restore` est le seul moyen de restaurer et est testé de bout en bout en CI ; un échec d'envoi est journalisé avec un code explicite.
- **CI :** pytest, import-linter, oxlint, `tsc`, dérive du contrat, registre des codes, test de restauration ; publication de l'image sur tag.

## UX & Interaction Patterns

- **Jetons (surcouche shadcn, thème clair seulement) :** `primary` #0F766E, `destructive` #DC2626, `status-ok/warning/info/violation` et leurs `*-surface`, `locked`/`locked-surface`, `row-hover`, `row-selected`, `row-selected-marker`, `active-cell-ring`, `availability-cell-border` ; contraste ≥ 4,5:1 (texte d'état) et ≥ 3:1 (interactif).
- **Typographie :** Aptos Display pour `page-title` (22 px/600) et `section-title` (16 px/600) ; Aptos pour `body` 14 px, `table` 13 px, `numeric` 13 px/500, `label` 12 px/500 ; repli `'Segoe UI', system-ui, sans-serif` ; chiffres tabulaires pour heures et volumes. Aucune police Aptos n'est servie.
- **Rayons et espacements :** `sm` 4, `md` 6, `lg` 8, `full` ; `table-row` 36, `table-row-compact` 28, `sidebar` 232, `side-panel` 400, `page-gutter` 24 (px) ; ombres réservées aux éléments flottants.
- **Une couleur ne porte jamais seule une information :** couleur + icône + libellé.
- **Coquille :** barre latérale fixe de 232 px avec la marque (logo facultatif ≤ 32 px + nom, le nom seul sans logo) et deux entrées seulement, « Mois de planification » et « Établissement » ; contenu pleine largeur ; chaque page vide montre un état vide rédigé.
- **Composants de base à installer :** `Button`, `Tabs`, `Sheet`, `Dialog`, `AlertDialog`, `Toast`, `Skeleton`, `Combobox`, `Popover`, `Table`, `Tooltip`, `Badge` ; Toast « Annuler » de 10 s et `Skeleton` de chargement prêts à l'emploi.
- **Empilement :** au plus un `Sheet` à la fois (navigation interne par remplacement du contenu avec « Retour ») ; seul un `AlertDialog` peut se placer au-dessus d'un `Sheet` ; règle portée par le code partagé.
- **Connexion :** identifiant, mot de passe, « Se connecter » ; message unique « Identifiant ou mot de passe incorrect » ; mot de passe vidé, identifiant conservé ; après expiration, retour à la page d'origine.
- **Erreur d'enregistrement :** Toast « Enregistrement impossible. Réessayer. », saisie conservée.
- **Voix :** phrases courtes, impersonnelles, vocabulaire du glossaire.

## Cross-Story Dependencies

- 1.1 est le préalable de toutes les autres stories (dépôt, squelette, CI, registre des codes et catalogue).
- 1.2 introduit la première table (`auth_session`) et donc la première migration Alembic ; 1.3 s'appuie sur la session (coquille affichée après connexion, redirection sur `401`).
- 1.4 dépend de 1.1 (CI, structure) et des migrations ; la sauvegarde avant migration qu'elle exige rejoint le mécanisme de 1.5.
- 1.5 ajoute le service `backup` au `compose.yaml` de 1.4.
- Les epics 2 à 7 réutilisent la coquille, les composants partagés, le catalogue, le client d'API généré et la protection des routes posés ici.
