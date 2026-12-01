# Epic 1 Context: Accéder à l'application en ligne

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Le Responsable planning se connecte à son compte sur une adresse HTTPS, choisit l'établissement dans lequel il travaille et retrouve la coquille de l'application (barre latérale, deux entrées) ; ses données sont sauvegardées chaque jour hors du serveur, dans l'UE. Une installation accueille désormais plusieurs établissements (Alliances françaises clientes) dont les données sont strictement isolées ; un compte peut accéder à un ou plusieurs d'entre eux. L'epic pose tout le socle des epics suivants : dépôt et CI, structure hexagonale, contrat d'API généré, catalogue de textes, jetons visuels, déploiement, sauvegarde restaurable, et enfin le modèle d'isolation par établissement dont dépendra chaque table métier. Les stories 1.1 à 1.5 sont terminées ; la 1.6 reste à faire et doit précéder l'epic 2.

## Stories

- Story 1.1 : Initialiser le dépôt, le squelette et la CI
- Story 1.2 : Se connecter avec le compte unique
- Story 1.3 : Coquille de l'application et fondations visuelles
- Story 1.4 : Mettre l'application en ligne en HTTPS
- Story 1.5 : Sauvegarder chaque jour et savoir restaurer
- Story 1.6 : Accéder à un ou plusieurs établissements

## Requirements & Constraints

- **Accès :** chacun se connecte avec son compte (identifiant + mot de passe). Comptes et établissements sont créés par l'exploitant de l'installation ; pas d'inscription en libre-service ni de rôles en V1 : tout compte rattaché à un établissement peut tout y faire. Mot de passe haché en Argon2id, jamais en clair.
- **Établissements :** un compte est rattaché à un ou plusieurs établissements ; le Responsable planning travaille toujours dans un seul à la fois, et ne voit ni ne modifie jamais les données d'un établissement auquel il n'est pas rattaché. Avec un seul établissement, aucun choix n'est demandé.
- **Plateforme :** web sur ordinateur (Chrome, Edge, Firefox récents), cible ≥ 1280 px ; ni tablette ni mobile.
- **Langue :** interface en français, toutes les chaînes par clés de traduction ; dates et heures par `Intl` (24 h, semaine au lundi) ; libellés extensibles de 30 %.
- **Sécurité et données :** tout en HTTPS (certificat gratuit renouvelé automatiquement) ; données hébergées dans l'UE ; journaux sans aucun nom de professeur.
- **Durabilité :** sauvegarde au moins quotidienne, restauration testée ; elle couvre toute l'installation (tous les établissements).
- **Disponibilité et coût :** interruption ponctuelle acceptable, sans astreinte ; budget modeste, adapté à quelques établissements sur une même installation.
- **Accessibilité WCAG 2.2 AA :** ordre de tabulation = ordre de lecture, `Échap` ferme l'élément du dessus et rend le focus, lisible à 200 %, états lus en texte, zones `aria-live`.
- **Hors périmètre (epic 8, après la V1) :** rôles et gestion des membres, double authentification, mot de passe oublié par courriel, journal d'audit, export et effacement d'un seul établissement.

## Technical Decisions

- **Deux unités :** la SPA (`app/`) affiche et saisit seulement ; tout calcul, vérification et export a lieu dans le serveur Python (`server/`, paquet `edt`).
- **Stack figée :** Python 3.14, FastAPI 0.165, SQLAlchemy 2.1, Alembic 1.20, import-linter 2.17, uv ; Node 26, React 19.3, Vite 8.4, TypeScript 7.0, Tailwind 4, shadcn/ui, React Router 8, TanStack Query 5, openapi-typescript 7.13 / openapi-fetch 0.17 ; Caddy 2.11, Docker Compose v2.
- **Hexagonal, contrôlé en CI :** `domain/` n'importe que la bibliothèque standard ; `sqlalchemy` seulement dans `adapters/db`, `fastapi` seulement dans `web/`.
- **Contrat d'API :** l'OpenAPI de FastAPI est la seule source des types ; `app/src/api/schema.d.ts` est généré (jamais édité), la CI échoue s'il dérive. Appels par openapi-fetch, données serveur par TanStack Query uniquement (pas de store global) ; filtres, tri et onglet ouvert dans l'URL.
- **Codes et catalogue :** le serveur renvoie des `{code, params}` ; codes MAJUSCULES_SNAKE déclarés une fois dans `domain/codes.py`, textes dans `i18n/fr.json` ; un test CI vérifie que chaque code a sa clé (le nouveau `ETABLISSEMENT_INTROUVABLE` compris).
- **API :** REST `snake_case`, erreurs `{code, params, details}` (422 règle, 409 conflit, 401 session). Code en anglais (`establishment`, `account`…). Configuration par variables `EDT_*`. Journaux JSON sur stdout.
- **Accès (comptes, session en base) :** CLI de l'exploitant : `edt create-account` (Argon2id, `--reset`), `edt create-establishment <nom>`, `edt list-establishments`, `edt grant --username <compte> --establishment <id>`, `edt revoke --username <compte> --establishment <id>`. Session en table `auth_session`, cookie `HttpOnly; Secure; SameSite=Strict`, expiration glissante ; tentatives limitées ; toutes les routes `/api/*` protégées sauf `/api/auth/login` ; `401 SESSION_EXPIREE` ; retour après connexion limité aux chemins internes.
- **Isolation des établissements (base partagée) :**
  - Tables `establishment` (nom ; pays, logo, seuil viendront avec l'epic 2) et `account_establishment(account_id, establishment_id)` pour l'appartenance.
  - Toute table métier porte `establishment_id` (non nul, clé étrangère), sans exception — y compris les futures `holiday_load` et `holiday_override`. Seules `account`, `auth_session`, `establishment` et `account_establishment` en sont dispensées. Un test parcourt les métadonnées SQLAlchemy et échoue si une table l'oublie.
  - Routes métier sous `/api/establishments/{establishment_id}/…` ; une dépendance FastAPI vérifie l'appartenance du compte et répond `404 ETABLISSEMENT_INTROUVABLE` sinon (jamais 403, pour ne pas révéler l'existence). `GET /api/establishments` liste les établissements du compte.
  - Chaque méthode de dépôt reçoit `establishment_id` et filtre dessus ; une ligne d'un autre établissement est « introuvable », donc aucune référence ne peut viser un autre établissement. Un test d'API par ressource vérifie qu'un compte A ne lit ni n'écrit chez B.
  - Côté SPA, l'établissement actif vit dans l'URL (`/e/{id}/mois`, `/e/{id}/etablissement`…), jamais dans un état global ni dans la session serveur ; le dernier choisi est mémorisé dans le navigateur pour rediriger `/`.
  - Chaque ligne de journal d'une requête métier porte `establishment_id`.
- **Persistance :** un seul fichier SQLite (WAL, clés étrangères) pour toute l'installation ; schéma modifié uniquement par migrations Alembic commitées, jamais de retour arrière ; sauvegarde automatique avant migration au démarrage.
- **Déploiement :** `deploy/compose.yaml` (`caddy`, `server` à un seul worker uvicorn, `backup`), image multi-arch sur GHCR ; aucun changement induit par le multi-établissements (une base, une image).
- **Sauvegarde :** copie cohérente SQLite chiffrée vers un S3 UE (`EDT_BACKUP_*`), rétention 30 jours, `deploy/restore` testé en CI.

## UX & Interaction Patterns

- **Coquille :** barre latérale fixe de 232 px avec la marque d'établissement (logo facultatif ≤ 32 px + nom, le nom seul sans logo) et deux entrées seulement, « Mois de planification » et « Établissement » ; toutes les pages d'un établissement sont sous `/e/{id}/…`, si bien que deux onglets du navigateur peuvent rester sur deux établissements différents. `/` mène à `/e/{id}/mois`.
- **Marque = sélecteur :** avec plusieurs établissements, la marque est un bouton à chevron qui ouvre un `DropdownMenu` (liste des établissements, l'actif coché) ; changer d'établissement ouvre sa page Mois de planification. Avec un seul, elle reste un simple affichage.
- **Après la connexion :** un seul établissement → entrée directe ; plusieurs → le dernier utilisé, ou la surface « Choix de l'établissement » (liste nom + logo, un clic y entre) si aucun n'a jamais été choisi ; aucun → surface « Aucun établissement » : « Aucun établissement ne vous est encore ouvert. Contactez la personne qui gère l'application. » et « Se déconnecter ».
- **Premier lancement (préparé pour l'epic 2) :** il se déclenche à l'entrée dans un établissement dont le pays n'est pas encore réglé (le nom est déjà saisi par l'exploitant).
- **Jetons et composants :** déjà en place (story 1.3) ; respecter la règle « couleur + icône + libellé », l'empilement (un seul `Sheet`, seul un `AlertDialog` au-dessus), le Toast « Enregistrement impossible. Réessayer. » avec saisie conservée.
- **Connexion :** message unique « Identifiant ou mot de passe incorrect » ; mot de passe vidé, identifiant conservé ; après expiration, retour à la page d'origine (désormais une page `/e/{id}/…`).
- **Voix :** phrases courtes, impersonnelles, vocabulaire du glossaire ; tous les textes depuis le catalogue.

## Cross-Story Dependencies

- 1.1 à 1.5 sont livrées : la 1.6 réutilise la CLI et le schéma `account` de 1.2 (qui accepte déjà plusieurs comptes ; le titre « compte unique » de 1.2 est historique), la coquille et la marque de 1.3, la journalisation de 1.4 et n'a aucun impact sur la sauvegarde de 1.5.
- 1.6 crée les deux premières tables liées aux établissements (nouvelle migration Alembic) et la dépendance d'appartenance ; elle doit être faite avant la story 2.1, qui enregistre pays, logo et seuil sur l'établissement actif créé ici.
- Les epics 2 à 7 réutilisent tout ce socle : chaque nouvelle table porte `establishment_id`, chaque route vit sous `/api/establishments/{id}`, chaque page sous `/e/{id}/…`, et chaque ressource ajoute son test d'isolation A/B. La file de génération par établissement (epic 4) et l'epic 8 s'appuient sur ce modèle.
