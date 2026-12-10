---
name: 'emploi du temps'
type: architecture-spine
purpose: build-substrate
altitude: feature
paradigm: 'hexagonal (ports et adaptateurs), cœur de domaine pur'
scope: 'V1 complète de l''application emploi du temps : FR-1 à FR-28 et NFR du PRD'
status: final
created: '2026-11-29'
updated: '2026-12-01'
binds: [FR-1, FR-2, FR-3, FR-4, FR-5, FR-6, FR-7, FR-8, FR-9, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, FR-16, FR-17, FR-18, FR-19, FR-20, FR-21, FR-22, FR-23, FR-24, FR-25, FR-26, FR-27, FR-28]
sources:
  - _bmad-output/planning-artifacts/prds/prd-emploi-du-temps-2026-11-29/prd.md
  - _bmad-output/planning-artifacts/prds/prd-emploi-du-temps-2026-11-29/addendum.md
  - _bmad-output/planning-artifacts/ux-designs/ux-emploi-du-temps-2026-11-29/DESIGN.md
  - _bmad-output/planning-artifacts/ux-designs/ux-emploi-du-temps-2026-11-29/EXPERIENCE.md
companions: []
---

# Architecture Spine — emploi du temps

## Design Paradigm

**Hexagonal (ports et adaptateurs)**, côté serveur Python. Le domaine est pur : il ne connaît ni la base, ni le web, ni OR-Tools. La SPA React est un client mince du serveur.

| Couche | Emplacement | Contenu | Peut dépendre de |
| --- | --- | --- | --- |
| domaine | `server/src/edt/domain/` | entités, `lessons` (séances et rattrapages), `verifier` (C-1..C-8), `workload`, `preferences` (scores P-1..P-4), `fingerprint`, `diagnosis` (causes et pistes), `views` (`PlanningView`, `ExportView`), `codes`, ports | bibliothèque standard uniquement |
| application | `server/src/edt/application/` | cas d'usage (créer un mois, générer, verrouiller, remplacer, exporter…) et transactions | domaine |
| adaptateurs | `server/src/edt/adapters/` | `db/` (SQLAlchemy), `solver/` (CP-SAT), `holidays/`, `exports/` | domaine (implémente ses ports) |
| web | `server/src/edt/web/` | routes FastAPI, schémas Pydantic, authentification, câblage | application |
| SPA | `app/` | écrans, tableaux, client API généré | contrat OpenAPI uniquement |

```mermaid
flowchart LR
  SPA["app/ (SPA React)"] -->|HTTP, contrat OpenAPI| WEB[web]
  WEB --> APP[application]
  APP --> DOM[domaine]
  DB[adapters/db] --> DOM
  SOL[adapters/solver] --> DOM
  HOL[adapters/holidays] --> DOM
  EXP[adapters/exports] --> DOM
  WEB -. câblage au démarrage .-> DB
  WEB -. câblage au démarrage .-> SOL
  WEB -. câblage au démarrage .-> HOL
  WEB -. câblage au démarrage .-> EXP
```

## Invariants & Rules

### AD-1 — Deux unités : SPA React et serveur Python [ADOPTED]

- **Binds:** all
- **Prevents:** un second moteur de règles côté client, ou un solveur JavaScript.
- **Rule:** la SPA (`app/`) ne fait qu'afficher et saisir. Tout calcul de règle, toute génération, toute vérification et tout export ont lieu dans le serveur Python (`server/`).

### AD-2 — Sens des dépendances hexagonal [ADOPTED]

- **Binds:** all (serveur)
- **Prevents:** un domaine couplé à SQLAlchemy, FastAPI ou OR-Tools, et donc un vérificateur impossible à tester seul.
- **Rule:** les imports suivent le diagramme du paradigme. `domain/` n'importe rien hors de la bibliothèque standard. `ortools` n'est importé que dans `adapters/solver/`, `sqlalchemy` que dans `adapters/db/`, `fastapi` que dans `web/`. Un contrat import-linter fait échouer la CI à toute violation.

### AD-3 — Un seul contrat d'API, généré [ADOPTED]

- **Binds:** all (frontière SPA/serveur)
- **Prevents:** des types écrits à la main qui divergent du serveur.
- **Rule :**
  - **Source unique :** le schéma OpenAPI produit par FastAPI est la seule source des types de la SPA.
  - **Génération :** `app/src/api/schema.d.ts` est généré par openapi-typescript 7, lancé avec son propre TypeScript 5 isolé (`npx -p openapi-typescript@7 -p typescript@5 openapi-typescript …`), car il n'est pas compatible avec le TypeScript 7 du projet. Ce fichier n'est jamais modifié à la main.
  - **Appels :** tous passent par le client openapi-fetch.
  - **Contrôle :** la CI régénère le fichier et échoue s'il diffère de la version commitée.

### AD-4 — Les règles n'existent qu'une fois, dans le domaine [ADOPTED]

- **Binds:** FR-12, FR-14, FR-16, FR-19, FR-21, FR-23, FR-26
- **Prevents:** deux implémentations des règles, des pistes ou de la charge (solveur, édition manuelle, remplacement, interface) qui ne disent pas la même chose.
- **Rule :**
  - **Vérificateur :** `domain/verifier` est la référence de C-1..C-8. Il n'importe jamais le solveur et il est couvert par des tests unitaires par contrainte.
  - **Calculs serveur :** le refus d'une modification (FR-21), les candidats au remplacement (FR-19) et les raisons « grisées » de l'interface sont calculés par le serveur avec ce vérificateur.
  - **Charge :** `domain/workload.assigned_minutes` est la seule fonction de charge. Elle compte la durée effective des séances, allongements compris. Le seuil de dépassement est un **pourcentage entier**, et C-6 se teste en entiers : `assigned × 100 ≤ planned × (100 + pct)`. Le solveur pose C-6 avec la même formule, et un test vérifie que la charge calculée par le solveur et celle calculée par le domaine sont égales.
  - **Pistes :** `domain/diagnosis` est le seul générateur de pistes (FR-16), et FR-19 s'en sert quand il n'y a aucun candidat.
  - **SPA :** elle affiche les codes reçus et ne réévalue jamais une règle.

### AD-5 — Le statut de conformité n'est jamais une donnée stockée [ADOPTED]

- **Binds:** FR-14, FR-26, NFR exactitude, UX statuts d'un mois
- **Prevents:** un « 0 violation » périmé après une modification, un export non conforme, ou deux définitions de « données modifiées ».
- **Rule :**
  - **Vérification :** chaque lecture du statut d'un mois et chaque export relancent le vérificateur sur les données actuelles du mois. L'endpoint d'export vérifie lui-même et refuse s'il trouve une violation.
  - **Empreinte :** `domain/fingerprint` est la seule fonction d'empreinte, en JSON canonique versionné (`v1:`) puis SHA-256. Elle porte sur les entrées du mois, en excluant les affectations, les verrous, les noms, les horodatages et la source des jours fériés.
  - **Run :** chaque génération stocke son empreinte et son `ProblemSnapshot`. « Données modifiées depuis la génération » compare l'empreinte actuelle à celle du dernier run `réussie`. Le détail (« 1 groupe ajouté ») se calcule par différence avec le snapshot stocké.
  - **Exports :** chaque export écrit un `export_record` (date, format, vues, empreinte des affectations). « Exporté le … · modifié depuis » compare cette empreinte aux affectations actuelles.
  - **Statut du mois :** il est calculé par le serveur seul, dans l'ordre de priorité de l'UX, et renvoyé à la SPA.

### AD-6 — Écritures des affectations : des chemins fermés [ADOPTED]

- **Binds:** FR-7, FR-11, FR-20, FR-21, FR-22, C-8
- **Prevents:** deux propriétaires de la salle d'un groupe, des écritures concurrentes, ou une génération qui écrase un verrou.
- **Rule :**
  - **Tables d'affectation :** il y en a deux. `lesson_assignment(group_id, date, start_minute, teacher_id, locked)` porte le professeur de chaque séance. `group_room_assignment(group_id, room_id, locked)` porte la salle du groupe pour la session (C-8). Un verrou est un simple drapeau sur une ligne. « Verrouiller tout le groupe » pose ce drapeau sur les lignes existantes, sans héritage implicite. Le CRUD des groupes n'expose pas la salle.
  - **Chemins d'écriture permis :**
    - **Fin d'une génération réussie :** dans une seule transaction, elle remplace toutes les lignes **non verrouillées** du mois.
    - **Action manuelle validée :** une modification, un remplacement ou une restauration passe par un cas d'usage qui vérifie, écrit, et **verrouille** la ligne. Le déverrouillage est aussi une action manuelle.
    - **Suppression d'une entité référencée** (groupe, salle, séance disparue) : son cas d'usage supprime explicitement les affectations concernées dans la même transaction. Il n'y a pas de cascade silencieuse.
  - **Absence :** une absence saisie après la génération, sur la fiche du professeur ou dans le mois, ne désaffecte jamais. Le vérificateur signale la violation C-2, et la SPA propose les remplaçants (FR-19).
  - **Une génération à la fois :** le serveur tourne avec **un seul worker uvicorn**. Un index unique partiel sur `generation_run(establishment_id)` (statuts `en_attente` et `en_cours`) garantit une seule génération à la fois par établissement. Les runs de tous les établissements passent par une file unique : un seul processus solveur tourne à la fois sur l'installation, les autres restent `en_attente` (la SPA affiche « En file d'attente »). Pendant une génération, toute écriture sur ce mois est refusée (`GENERATION_EN_COURS`).

### AD-7 — Le solveur tourne à part, sur une photographie figée [ADOPTED]

- **Binds:** FR-11, FR-15, NFR performance, UX « calcul en arrière-plan, annulable »
- **Prevents:** un calcul qui bloque le serveur web, qui lit la base pendant qu'elle change, qui ne peut pas s'annuler, ou qui écrit un résultat non vérifié.
- **Rule :**
  - **Entrée :** le cas d'usage construit un `ProblemSnapshot`, une structure de données pure et sérialisable, à partir des seules tables du mois (AD-18). Le solveur ne reçoit que ce snapshot.
  - **Exécution :** le solveur tourne dans un **processus séparé**. La cible est moins de 2 min sur le jeu de référence, avec une limite dure de 5 min.
  - **Sortie :** il rend soit un planning complet, soit un diagnostic. Il ne rend jamais un planning partiel.
  - **Revérification :** avant toute écriture, le planning rendu est revérifié par `domain/verifier`. Une violation fait passer le run à `échouée` avec le code `SOLVEUR_INCOHERENT`.
  - **États :** `en_attente`, `en_cours`, `réussie`, `infaisable`, `annulée`, `échouée`. Le run stocke en base ses dates de début et de fin et son diagnostic.
  - **Suivi :** la SPA suit le run actif au niveau de toute l'application, en l'interrogeant toutes les 2 s, pour afficher le Toast de résultat sur n'importe quelle page.
  - **Limite atteinte avec un planning valide mais sans optimum prouvé :** le planning est accepté. Le run passe à `réussie` avec l'avertissement `OPTIMISATION_NON_TERMINEE`, que la SPA affiche discrètement.
  - **Limite dépassée sans solution :** le run passe à `échouée` avec le code `DELAI_DEPASSE`.
  - **Annulation :** elle arrête le processus et ne modifie aucune affectation.
  - **Redémarrage :** au démarrage du serveur, tout run resté `en_cours` passe à `échouée`.

### AD-8 — Modèle CP-SAT : contraintes, préférences, diagnostic [ADOPTED]

- **Binds:** FR-12, FR-13, FR-15, FR-16, FR-22
- **Prevents:** une somme pondérée qui sacrifie une préférence de rang supérieur, deux définitions des préférences, ou un diagnostic illisible.
- **Rule :**
  - **Contraintes strictes :** C-1..C-8 sont des contraintes dures. Chaque famille de contraintes, appliquée à une entité (professeur, salle, groupe, verrou), est conditionnée par un littéral d'hypothèse nommé `(code_contrainte, entité)`.
  - **Diagnostic :** en cas d'infaisabilité, le noyau est réduit à un ensemble **minimal** par des résolutions successives, dans le budget de temps d'AD-7. Il est ensuite traduit en causes `{code, params}` par `domain/diagnosis`.
  - **Scores des préférences :** les scores P-1..P-4 sont définis une seule fois, comme fonctions de `domain/preferences` en entiers. Le solveur les encode, et les tests les recalculent sur le planning rendu.
  - **Ordre :** l'optimisation est **lexicographique** : P-4, puis P-2, puis P-3, puis P-1. Chaque niveau est figé avant de passer au suivant. Le run enregistre si l'optimum de chaque niveau est prouvé.
  - **Contrôle CI :** sur le jeu de référence, l'optimum de chaque niveau doit être prouvé dans le budget de temps.
  - **Verrous :** les affectations verrouillées sont des égalités fixées avant la résolution.

### AD-9 — Le serveur parle en codes, un seul catalogue traduit [ADOPTED]

- **Binds:** FR-2, FR-10, FR-15, FR-16, FR-17, FR-19, FR-21, FR-24, FR-25, UX langue et formats
- **Prevents:** des phrases françaises codées en dur, des codes en double, ou une SPA et des exports qui mettent en forme différemment.
- **Rule :**
  - **Format :** toute erreur, raison de refus, cause, piste ou avertissement renvoyé par le serveur est un objet `{code, params}`.
  - **Codes :** ils sont déclarés une seule fois, dans le registre `domain/codes.py`, en MAJUSCULES_SNAKE. Les codes de contrainte sont préfixés `C1_`…`C8_`.
  - **Catalogue :** le catalogue unique est `i18n/fr.json`, à la racine du dépôt. La SPA l'importe et les exports le lisent. Les messages utilisent des paramètres simples `{nom}`, et les pluriels des clés `_one` / `_other`. Un test CI vérifie que chaque code du registre a sa clé.
  - **Paramètres :** ce sont des valeurs brutes, noms d'affichage compris. Leur suffixe fixe leur mise en forme : `_date` (date ISO), `_minute` (heure de la journée), `_minutes` (durée), `_pct`. La SPA (`Intl`) et les exports (Babel) appliquent la même table de correspondance, tirée du catalogue.

### AD-10 — Représentation du temps [ADOPTED]

- **Binds:** all
- **Prevents:** des conversions de fuseau, des heures en chaînes de caractères et des arrondis entre solveur, base et interface.
- **Rule :** tout est exprimé en **heure locale de l'établissement, sans fuseau** et sans conversion. Les dates sont des `date` ISO `AAAA-MM-JJ`. Les heures de la journée et les durées sont des **minutes entières** (`540` = 9 h), dans la base, l'API, le domaine et le solveur. Les jours de la semaine sont des entiers ISO (1 = lundi). Seuls les horodatages techniques sont en UTC ISO 8601.
  - **Absence :** un intervalle semi-ouvert `[start_date start_minute, end_date end_minute)` ; une journée entière va de `0` à `1440`. Exemple : « du 3 au 14 mars, départ le 3 à 13 h » = `(2027-03-03, 780) → (2027-03-14, 1440)`. Une fin qui ne suit pas le début est refusée (`ABSENCE_INVALIDE`, avec `field`).

### AD-11 — Séances calculées, clé stable

- **Binds:** FR-8, FR-9, FR-10, FR-17, FR-18, FR-21, C-7, C-8
- **Prevents:** des séances stockées qui deviennent fausses, ou des affectations orphelines après un changement d'horaire ou un allongement.
- **Rule :**
  - **Calcul :** les séances ne sont pas une table éditable. `domain/lessons` les recalcule par une fonction pure à partir des horaires **figés dans la session** (AD-18), des jours fériés du mois et des choix de rattrapage.
  - **Rattrapages :** les séances ajoutées en fin de session et les allongements sont déterminés de façon déterministe **avant** la résolution. Un allongement ne modifie que l'**heure de fin** d'une séance.
  - **Clé :** l'identité d'une séance est `(group_id, date, start_minute)`.
  - **Modification d'horaire :** modifier les horaires d'une session déjà planifiée passe par un cas d'usage qui, après confirmation, supprime toutes les affectations de cette session (AD-6).
  - **Avertissements :** une incohérence entre volume et horaires, une séance retirée ou des heures manquantes ne sont pas des violations. Ce sont des avertissements `{code, params}` recalculés à chaque lecture, qui ne bloquent pas l'export.
  - **Affectation orpheline :** une affectation dont la séance n'existe plus est une violation `SEANCE_INEXISTANTE`, verrouillée ou non. Elle n'est jamais effacée en silence.

### AD-12 — Jours fériés : adaptateurs par source et surcouche manuelle [ADOPTED]

- **Binds:** FR-3, FR-10
- **Prevents:** un appel réseau pendant la génération, une correction écrasée par un rechargement, ou un mois calculé sur une liste jamais chargée.
- **Rule :**
  - **Sources :** il y a un port `HolidaySource` par source.
    - **France :** `calendrier.api.gouv.fr/jours-feries/<zone>`. La zone (`metropole`, `alsace-moselle`…) est un réglage de l'établissement.
    - **Japon :** CSV du Cabinet Office (`https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv`, Shift_JIS), pour les années qu'il contient.
    - **Autres pays, et repli si une source officielle est injoignable ou n'a pas l'année :** la bibliothèque python-holidays (MIT), embarquée dans le serveur, en version figée ; jours nationaux seulement ; les dates islamiques estimées sont stockées « à confirmer ». Nager.Date est abandonné (sponsoring exigé pour un usage commercial, Golfe et Proche-Orient non couverts). Décision du 2026-12-06, après recherche des sources gouvernementales.
  - **Chargement :** il se fait sur demande, une fois par `(établissement, pays, année)`, dans une table `holiday_load` qui garde la source et la date de consultation.
  - **Corrections :** propres à chaque établissement, elles sont stockées à part, indexées par date seule, et elles gagnent toujours. La liste effective est calculée par une seule fonction, `effective(année)`.
  - **Création d'un mois :** si l'année n'a jamais été chargée, la création est refusée (`JOURS_FERIES_NON_CHARGES`), sauf confirmation explicite d'une saisie manuelle.
  - **Pas de réseau :** la génération et le calcul des séances ne font jamais d'appel réseau.

### AD-13 — Une seule projection du planning pour le tableau et les exports [ADOPTED]

- **Binds:** FR-23, FR-24, FR-25, FR-26, UX tableau de planning
- **Prevents:** un tableau à l'écran, un Excel et un PDF qui ne montrent pas les mêmes données.
- **Rule :**
  - **Projection :** `domain/views` construit la seule projection `PlanningView` : lignes de séance, groupements par professeur ou par salle, sous-totaux. L'API du tableau et `ExportView` (générale, par professeur, par salle) en dérivent tous deux.
  - **Rendu :** `adapters/exports/xlsx` (XlsxWriter) et `adapters/exports/pdf` (WeasyPrint, HTML vers PDF, A4 paysage) ne font que rendre `ExportView`.
  - **Contenu :** chaque export porte le nom et le logo de l'établissement, et la mention de vérification d'AD-5. Le nom du fichier vient d'un modèle du catalogue.
  - **Polices :** les PDF intègrent la police libre Inter. Aptos n'est jamais servie ni intégrée.

### AD-14 — Persistance SQLite, migrations, sauvegarde UE [ADOPTED]

- **Binds:** all, NFR durabilité, RGPD
- **Prevents:** des schémas modifiés à la main, une sauvegarde incohérente ou hors UE, ou des données personnelles impossibles à effacer.
- **Rule :**
  - **Base :** un seul fichier SQLite, en mode WAL, avec les clés étrangères activées. Toutes les données y vivent, logo compris.
  - **Logo :** PNG ou SVG d'1 Mo au plus. Un SVG est converti en PNG à l'envoi, et seul le PNG est conservé.
  - **Schéma :** il ne change que par une migration Alembic commitée, qui avance toujours, sans retour en arrière. Une sauvegarde est faite automatiquement avant chaque migration au démarrage.
  - **Sauvegarde quotidienne :** une copie cohérente (API `backup` de SQLite), **chiffrée**, est envoyée vers un stockage objet compatible S3 **situé dans l'UE**, avec une rétention de 30 jours. Le script `deploy/restore` est le seul moyen de restaurer, et il est testé en CI.
  - **Périmètre :** la sauvegarde et la restauration portent sur toute l'installation. L'export et l'effacement des données d'un seul établissement sont prévus dans l'epic Commercialiser (epic 8).
  - **Professeurs :** un professeur est **archivé**, jamais supprimé (FR-5). Un cas d'usage d'anonymisation remplace son nom tout en gardant l'historique (RGPD).

### AD-15 — Déploiement portable, livraison par image [ADOPTED]

- **Binds:** NFR disponibilité, sécurité, données UE, coût
- **Prevents:** une dépendance à un service propriétaire d'hébergeur, des mises à jour faites à la main sur le serveur, ou un environnement de dev qui diffère de la production.
- **Rule :**
  - **Composition :** un seul `deploy/compose.yaml` avec trois services :
    - `caddy` : HTTPS automatique Let's Encrypt pour le nom de domaine de `EDT_DOMAIN`, et reverse proxy ;
    - `server` : FastAPI avec un seul worker, qui sert la SPA compilée sur `/` et l'API sous `/api` ;
    - `backup` : la sauvegarde quotidienne d'AD-14.
  - **Données et configuration :** le fichier SQLite vit sur un volume nommé. La configuration passe uniquement par des variables d'environnement `EDT_*`, depuis un `.env` jamais commité.
  - **Image :** elle part de `python:3.14-slim` (Debian, avec Pango et HarfBuzz pour WeasyPrint), et elle est construite pour `linux/arm64` et `linux/amd64`.
  - **Livraison :** la CI construit l'image et la publie sur GHCR, avec un tag par version. En production, on met à jour avec `docker compose pull && docker compose up -d`. Le retour arrière se fait par le tag précédent, puis par une restauration si une migration a eu lieu.
  - **Dev local :** le serveur de Vite redirige `/api` vers uvicorn en local. Il n'y a jamais de middleware CORS.
  - **Hébergement :** la cible est Oracle Cloud Always Free, région UE (ARM, 2 OCPU, 12 Go). Le plan B est n'importe quel VPS Linux de l'UE.

### AD-16 — Accès : comptes, session en base [ADOPTED]

- **Binds:** FR-27, FR-28, NFR sécurité, UX session expirée
- **Prevents:** plusieurs mécanismes d'authentification, une route oubliée sans protection, ou une redirection ouverte.
- **Rule :**
  - **Comptes :** plusieurs comptes, créés par l'exploitant avec la CLI : `edt create-account` (mot de passe haché avec Argon2id, `--reset` pour le réinitialiser), `edt create-establishment <nom>`, `edt grant <compte> <établissement>` et `edt revoke <compte> <établissement>`. Pas de rôles en V1 (AD-19 pour l'appartenance).
  - **Session :** un identifiant aléatoire dans un cookie `HttpOnly; Secure; SameSite=Strict`, qui renvoie à la table `auth_session`. L'expiration est glissante, et chaque réponse authentifiée donne l'échéance à la SPA.
  - **Connexion :** les tentatives sont limitées.
  - **Protection :** toutes les routes `/api/*` exigent la session, sauf `/api/auth/login`. Cette protection est une dépendance FastAPI posée au routeur racine.
  - **Expiration :** une session expirée renvoie `401` avec le code `SESSION_EXPIREE`. Le retour après connexion n'accepte que des chemins internes.

### AD-17 — Côté SPA : état serveur par TanStack Query, annulation par action inverse

- **Binds:** all (SPA), UX « Annuler » 10 s
- **Prevents:** deux façons de gérer les données du serveur, ou une annulation qui laisse un état différent de l'état d'origine.
- **Rule :**
  - **Données serveur :** toute donnée venant du serveur passe par TanStack Query, au-dessus du client d'AD-3. Aucune donnée serveur n'est copiée dans un store global.
  - **État d'interface :** les filtres, le tri et l'onglet ouvert vivent dans l'URL. Le reste de l'état d'interface reste local au composant.
  - **Annuler :** l'« Annuler » d'un Toast, qu'il porte sur une affectation, un remplacement groupé ou une ligne de configuration, appelle sur le serveur une restauration de l'état précédent exact, verrou compris. Cette restauration peut être refusée avec un code. On ne retarde jamais l'envoi.

### AD-18 — Chaque mois de planification est autonome

- **Binds:** FR-2, FR-4, FR-5, FR-6, FR-7, FR-8, FR-11, mois indépendants (PRD §3), UX « valeurs habituelles et valeurs du mois »
- **Prevents:** un mois passé ou exporté modifié par un changement de l'établissement, ou un vérificateur et un solveur qui lisent des valeurs différentes.
- **Rule :**
  - **Création du mois :** le cas d'usage qui crée un mois **copie** dans des tables du mois :
    - les **professeurs du mois** : présence dans le mois, niveaux autorisés et préférés, volume horaire, indisponibilités récurrentes (`month_unavailability`) ;
    - le **seuil** de dépassement ;
    - les **jours fériés effectifs** des dates du mois, et les **jours travaillés exceptionnels effectifs** (story 2.10) ;
    - pour chaque session, les **horaires du type de cours** (jours, heures, volume, durée).
  - **Lecture :** le vérificateur, le solveur, la charge et l'empreinte ne lisent **que** ces tables.
  - **Établissement :** une modification de l'établissement ne touche jamais un mois existant. « Reprendre l'habituel » est une action explicite, ligne par ligne.
  - **Absences (exception) :** elles ne sont **pas copiées**. Ce sont des faits datés rattachés au professeur (`absence.teacher_id`), saisis à n'importe quelles dates. Le mois lit celles qui recoupent ses dates : vérificateur, solveur, charge, heures disponibles et empreinte ; la photographie du solveur (AD-7) les fige au lancement. Ajouter une absence change donc l'empreinte d'un mois déjà généré, ce qui déclenche FR-19 et l'avertissement de données modifiées.
  - **Professeurs archivés :** ils ne sont pas copiés dans les nouveaux mois. Archiver un professeur ne modifie aucun mois existant.
  - **Jours travaillés exceptionnels (story 2.10, option B) :** un jour travaillé tombé un jour sans cours habituel (dimanche, ou samedi sans type de cours) n'ajoute aucune séance d'office ; « Fériés et rattrapages » le propose comme date candidate pour replacer les séances retirées par un férié, et le Responsable décide mois par mois. Un jour travaillé qui a déjà des cours habituels les garde tels quels.
  - **Bornes :** une session et ses rattrapages restent dans le mois (`SESSION_HORS_MOIS`).
  - **Reprise du mois précédent :** elle copie les groupes (nom, niveau, type de cours), jamais leurs affectations.

### AD-19 — Isolation des établissements dans une base partagée [ADOPTED]

- **Binds:** FR-27, FR-28, all (données métier), RGPD
- **Prevents:** une Alliance qui lit ou modifie les données d'une autre, ou deux onglets qui écrivent dans le mauvais établissement.
- **Rule :**
  - **Colonne :** toute table métier porte `establishment_id` (non nul, clé étrangère vers `establishment`), sans exception — y compris `holiday_load` et `holiday_override`. Seules `account`, `auth_session`, `establishment` et `account_establishment` en sont dispensées. Un test parcourt les métadonnées SQLAlchemy et échoue si une table l'oublie.
  - **Appartenance :** `account_establishment(account_id, establishment_id)` dit qui accède à quoi.
  - **Routes :** les ressources métier vivent sous `/api/establishments/{establishment_id}/…`. Une dépendance FastAPI vérifie l'appartenance du compte ; sinon `404 ETABLISSEMENT_INTROUVABLE` (jamais 403, pour ne pas révéler qu'il existe). `GET /api/establishments` liste ceux du compte.
  - **Dépôts :** chaque méthode de dépôt reçoit `establishment_id` et filtre dessus ; une lecture par identifiant d'une ligne d'un autre établissement rend « introuvable ». Une référence entre lignes (salle d'un groupe, professeur d'une séance…) ne peut donc viser qu'une ligne du même établissement. Un test d'API par ressource vérifie qu'un compte A ne lit ni n'écrit chez B.
  - **SPA :** l'établissement actif est dans l'URL (`/e/{id}/mois`, `/e/{id}/etablissement`…), jamais dans un état global ni dans la session serveur. Le dernier choisi est mémorisé dans le navigateur pour la redirection de `/`.
  - **Journaux :** chaque ligne d'une requête métier porte `establishment_id`.

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Langue du code | Identifiants, fichiers, tables et routes en anglais, selon le glossaire. Textes destinés à l'utilisateur uniquement via le catalogue (AD-9). |
| Glossaire FR → code | Établissement `establishment` · Salle `room` · Niveau `level` (`A1`…`C2`) · Type de cours `course_type` · Session `session` · Mois de planification `planning_month` (`AAAA-MM`) · Professeur du mois `month_teacher` · Groupe `group` (table `class_group`) · Séance `lesson` · Professeur `teacher` · Niveaux autorisés / préférés `allowed_levels` / `preferred_levels` · Indisponibilité récurrente `weekly_unavailability` · Absence `absence` · Volume horaire prévu `planned_minutes` · Seuil de dépassement `overtime_threshold_pct` · Jour férié `holiday` · Affectation `lesson_assignment` / `group_room_assignment` · Verrou `locked` · Rattrapage `makeup` (`end_of_session` / `extension`) · Diagnostic `diagnosis` · Génération `generation_run` · Export `export_record` |
| Identifiants | Entier auto-incrémenté par table. Une séance n'a pas d'identifiant : elle a une clé naturelle (AD-11). |
| JSON de l'API | `snake_case` de bout en bout, sans conversion dans la SPA. Listes renvoyées nues, sans pagination (volume V1). |
| Erreurs | HTTP 4xx, corps `{"code": "...", "params": {...}, "details": [{code, params}, ...]}`. `422` pour une règle métier refusée, `409` pour un conflit (génération en cours), `401` pour une session expirée. |
| Routes | `/api/<ressources-au-pluriel>` en REST. Les actions métier sont des sous-ressources en verbe : `POST /api/planning-months/<id>/generate`, `.../cancel`, `.../exports`. |
| Journalisation | Format JSON sur stdout, une ligne par événement. Aucun nom de professeur dans les journaux, seulement des identifiants (RGPD). |
| Configuration | Variables `EDT_*`, lues une seule fois dans `server/src/edt/config.py`. |
| Données personnelles | Professeur : nom, niveaux, indisponibilités récurrentes, volume, absences (dates et heures seulement). Pas de motif d'absence ni de coordonnées. |
| Tests et CI | Serveur : pytest, avec des tests par contrainte du vérificateur, un jeu de référence (15 professeurs, 20 groupes) qui vérifie la génération en moins de 2 min et l'optimum prouvé, et un contrôle de l'affichage et des exports en moins de 5 s. SPA : oxlint et `tsc`. La CI exécute aussi import-linter (AD-2), la dérive du contrat (AD-3), le registre des codes (AD-9) et la restauration (AD-14). |

## Stack

| Name | Version |
| --- | --- |
| Python | 3.14 (image `python:3.14-slim`) |
| FastAPI | 0.165 |
| SQLAlchemy | 2.1 |
| Alembic | 1.20 |
| OR-Tools (CP-SAT) | 9.15 |
| XlsxWriter | 3.3 |
| WeasyPrint | 70 |
| Babel / import-linter | 2.19 / 2.17 |
| uv | version courante, figée dans la CI |
| Node.js | 26 LTS |
| React | 19.3 |
| Vite | 8.4 |
| TypeScript | 7.0 (projet) ; 5.x isolé pour le générateur d'AD-3 |
| Tailwind CSS (+ `@tailwindcss/vite`) | 4 |
| shadcn/ui (CLI `shadcn`) | courante à l'initialisation ; composants copiés dans `app/src/components/ui` |
| React Router (mode Declarative) | 8 |
| TanStack Query / Table / Virtual | 5 / 9 / 3 |
| openapi-typescript / openapi-fetch | 7.13 / 0.17 |
| Caddy | 2.11 |
| Docker Compose | v2 |

## Structural Seed

```text
bmad project/              # racine du futur dépôt Git dédié
  app/                     # SPA React (remplace la démo kanban actuelle)
    src/api/               # schema.d.ts généré + client openapi-fetch
    src/components/ui/     # composants shadcn
    src/features/          # establishment, months, planning, exports, auth
  server/
    src/edt/
      domain/              # lessons, verifier, workload, preferences, fingerprint, diagnosis, views, codes, ports
      application/
      adapters/db|solver|holidays|exports/
      web/
      config.py
    migrations/            # Alembic
    tests/                 # dont fixtures/reference/ (jeu de référence)
  i18n/fr.json             # catalogue unique (AD-9)
  deploy/                  # compose.yaml, Caddyfile, Dockerfile multi-arch, backup/, restore
  .github/workflows/       # CI et publication de l'image
```

```mermaid
flowchart LR
  U[Navigateur du Responsable planning] -->|HTTPS 443, EDT_DOMAIN| C[caddy]
  subgraph VPS["Serveur Linux UE (Oracle Always Free ARM, ou VPS de secours)"]
    C -->|reverse proxy| S["server : FastAPI (1 worker) + SPA compilée"]
    S --> W["processus solveur CP-SAT"]
    S --> D[("SQLite (volume)")]
    K[backup] --> D
  end
  S -->|une fois par pays et année| H["calendrier.api.gouv.fr / nagerholidays.com v4"]
  K -->|quotidien, chiffré| B[("Stockage objet S3 en UE")]
  G[CI GitHub] -->|image multi-arch| R[(GHCR)]
  R -->|docker compose pull| S
```

```mermaid
erDiagram
  ACCOUNT ||--o{ ACCOUNT_ESTABLISHMENT : "a accès"
  ESTABLISHMENT ||--o{ ACCOUNT_ESTABLISHMENT : ouvre
  ESTABLISHMENT ||--o{ PLANNING_MONTH : a
  ESTABLISHMENT ||--o{ ROOM : a
  ESTABLISHMENT ||--o{ COURSE_TYPE : a
  ESTABLISHMENT ||--o{ TEACHER : a
  TEACHER ||--o{ WEEKLY_UNAVAILABILITY : "habituelle"
  TEACHER ||--o{ ABSENCE : a
  PLANNING_MONTH ||--o{ MONTH_TEACHER : copie
  TEACHER ||--o{ MONTH_TEACHER : "est copié en"
  MONTH_TEACHER ||--o{ MONTH_UNAVAILABILITY : a
  PLANNING_MONTH ||--o{ MONTH_HOLIDAY : copie
  PLANNING_MONTH ||--o{ SESSION : regroupe
  COURSE_TYPE ||--o{ SESSION : "horaires figés dans"
  SESSION ||--o{ CLASS_GROUP : contient
  CLASS_GROUP ||--o{ MAKEUP_CHOICE : a
  CLASS_GROUP ||--o| GROUP_ROOM_ASSIGNMENT : "salle (C-8)"
  ROOM ||--o{ GROUP_ROOM_ASSIGNMENT : accueille
  CLASS_GROUP ||--o{ LESSON_ASSIGNMENT : "par séance (clé naturelle)"
  TEACHER ||--o{ LESSON_ASSIGNMENT : enseigne
  PLANNING_MONTH ||--o{ GENERATION_RUN : a
  PLANNING_MONTH ||--o{ EXPORT_RECORD : a
  ESTABLISHMENT ||--o{ HOLIDAY_LOAD : "pays + année"
  ESTABLISHMENT ||--o{ HOLIDAY_OVERRIDE : corrige
```

## Capability → Architecture Map

| Capability / Area | Lives in | Governed by |
| --- | --- | --- |
| FR-1, FR-2, FR-4, FR-5, FR-6, FR-7 saisie (établissement, valeurs habituelles, absences) | `application` + `features/establishment` | AD-9, AD-10, AD-14, AD-18 |
| FR-3 (jours fériés) | `adapters/holidays` | AD-12 |
| FR-7 lecture, FR-8, FR-9 (mois, sessions, groupes, professeurs du mois) | `application/months` | AD-6, AD-18 |
| FR-10, FR-17, FR-18 (séances, rattrapage) | `domain/lessons` | AD-10, AD-11 |
| FR-11, FR-13, FR-22 (génération) | `application/generate` + `adapters/solver` | AD-6, AD-7, AD-8 |
| FR-12, FR-14 (contraintes, vérification) | `domain/verifier` | AD-4, AD-5 |
| FR-15, FR-16 (diagnostic) | `adapters/solver` → `domain/diagnosis` | AD-4, AD-8, AD-9 |
| FR-19, FR-20, FR-21 (remplacement, ajustement) | `application` + `domain/verifier` | AD-4, AD-6, AD-17 |
| FR-23 (charge) | `domain/workload` | AD-4 |
| FR-24, FR-25, FR-26 (exports) | `domain/views` + `adapters/exports` | AD-5, AD-13 |
| FR-27, FR-28 (accès, choix de l'établissement) | `web/auth` + dépendance d'établissement | AD-16, AD-19 |
| NFR sécurité, données UE, durabilité, coût, exploitation | `deploy/`, `.github/` | AD-14, AD-15, AD-16 |

## Deferred

| Sujet | Pourquoi attendre | Revoir quand |
| --- | --- | --- |
| Bande « conforme » de FR-23 (égalité stricte ou tolérance) | Décision produit. Seul `domain/workload` la porte | Story FR-23 |
| Mise en page détaillée des exports | En attente d'un exemple du planning Excel actuel (PRD §10) | L'exemple est fourni ; AD-13 reste valable |
| Libellés du catalogue `i18n/fr.json` | Ils s'écrivent story par story ; la forme est fixée (AD-9) | Chaque story qui ajoute un code |
| Formules exactes des scores P-1..P-4 et algorithme de répartition des allongements | Internes à `domain/preferences` et `domain/lessons` ; leur unicité est fixée (AD-4, AD-8, AD-11) | Stories FR-13 et FR-17 |
| Réglage fin du solveur (workers, budget par niveau) | Dépend des mesures sur 2 OCPU ARM | Premier test de performance |
| Hébergeur S3 de la sauvegarde | Interchangeable derrière `EDT_BACKUP_*`, pourvu qu'il soit en UE (AD-14) | Mise en production |
| Nom de domaine | Exigé par Let's Encrypt (`EDT_DOMAIN`) ; un sous-domaine de l'Alliance ou un sous-domaine gratuit | Mise en production |
| Conditions d'utilisation de Nager.Date v4 | Sans objet depuis le 2026-12-06 : Nager.Date remplacé par python-holidays (MIT) | — |
| Garantie contre la récupération Oracle | Rien d'officiel ne promet que le paiement à l'usage l'évite ; la sauvegarde et le plan B en limitent l'impact | Si une instance est récupérée |
| Récupération du mot de passe oublié | Réinitialisation par la CLI `edt create-account --reset` | Epic 8 (courriel) |
| Supervision et alertes | Pas d'astreinte (NFR disponibilité) ; journaux stdout | Diffusion à d'autres Alliances |
| Rôles, double authentification, courriel, audit, export et effacement par établissement | Hors MVP (PRD §8.2) | Epic 8 |
| Saisie des disponibilités par les professeurs | Hors MVP (PRD §8.2) | V2 |
| PostgreSQL | SQLite suffit pour quelques établissements et un seul worker (AD-6, AD-19) | Au-delà d'une vingtaine d'établissements, ou s'il faut plusieurs workers |
| Création du dépôt Git dédié et de la CI GitHub Actions | **Préalable** : le dépôt actuel a pour racine `C:\Users\User` | Avant la première story |
