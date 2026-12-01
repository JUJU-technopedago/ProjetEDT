---
title: "Sprint Change Proposal — plusieurs établissements"
date: 2026-12-01
status: approved
scope: moderate
trigger: "spec 2.1 (Régler l'établissement), Open Question 1"
---

# Sprint Change Proposal : plusieurs établissements par installation

## 1. Résumé du problème

Julien veut commercialiser **emploi du temps** auprès d'autres Alliances françaises (décision du 2026-11-29, notée dans `deferred-work.md` et la spec 1.2). Le PRD V1 prévoit un seul compte et un seul établissement (§3, §8.2), et l'architecture n'isole aucune donnée par client.

Le problème est apparu en préparant la story 2.1 : elle crée la **première table métier** (`establishment`, une ligne unique). Toutes les tables de l'epic 2 en dépendront. C'est le dernier moment où passer en multi-établissements ne coûte aucune migration de données : aucune table métier n'existe encore.

**Type :** changement de stratégie (nouveau débouché commercial).

## 2. Analyse d'impact

| Élément | Impact |
|---|---|
| Epic 1 (terminé) | Rouvert : nouvelle story 1.6 « Accéder à un ou plusieurs établissements ». Les stories 1.1 à 1.5 restent valables (le schéma `account` accepte déjà plusieurs comptes) |
| Epic 2 | Réalisable tel quel après la 1.6. Story 2.1 : critères ajustés (l'établissement existe déjà ; « premier lancement » = pays non réglé) |
| Epics 3 à 7 | Pas de changement de contenu. Toutes leurs tables portent `establishment_id`, et leurs routes vivent sous `/api/establishments/{id}` (AD-19). La file de génération (AD-6) touche l'epic 4 |
| Nouvel epic 8 | « Commercialiser » : rôles, 2FA, mot de passe oublié par courriel, audit, export et effacement par établissement |
| PRD | Glossaire, §2.2, FR-27, nouvelle FR-28, §6 coût, §8.2 |
| Architecture | Nouvelle AD-19 ; AD-6, AD-12, AD-14 et AD-16 amendées ; diagramme ER ; section Deferred |
| UX | Marque = sélecteur d'établissement ; surfaces « Choix de l'établissement » et « Aucun établissement » ; URL `/e/{id}/…` ; premier lancement redéfini |
| Déploiement, sauvegarde, CI | Aucun changement : toujours une seule base SQLite, une seule image |

## 3. Approche retenue

**Ajustement direct** (option 1). Pas de retour arrière : aucun code métier n'existe encore. Le MVP fonctionnel (FR-1 à FR-26) ne change pas.

Décisions de Julien (2026-12-01) :
- **Isolation :** base partagée, une colonne `establishment_id` sur chaque table métier. Écartés : un fichier SQLite par client (plomberie et migrations multipliées), une installation par client (exploitation coûteuse).
- **Comptes :** un compte peut avoir accès à plusieurs établissements (table d'appartenance, sélecteur).
- **Périmètre :** modèle de données et accès maintenant (story 1.6), fonctions de commercialisation dans l'epic 8 à la fin du backlog.

Effort : moyen (une story, plus un peu de surcoût par story pour le filtrage et les tests d'isolation). Risque : faible. Délai : une story de plus avant la 2.1.

## 4. Modifications détaillées

### 4.1 PRD (`prds/prd-emploi-du-temps-2026-11-29/prd.md`)

- **§3 Établissement :** « l'Alliance française configurée, avec son pays. Il y en a un seul en V1. » → « une Alliance française cliente, avec son **pays**. Une installation en accueille plusieurs ; leurs données sont strictement isolées les unes des autres. »
- **§3 Responsable planning :** « l'unique utilisateur de l'application » → « utilisateur de l'application, qui a accès à un ou plusieurs établissements. Il travaille toujours dans un seul établissement à la fois. »
- **§2.2 :** suppression de « Les autres Alliances françaises ».
- **FR-27 :** « avec un compte unique » → « avec son compte » ; l'hypothèse « ni gestion d'utilisateurs, ni rôles » devient « Les comptes et les établissements sont créés par l'exploitant de l'installation (pas d'inscription en libre-service en V1). Il n'y a pas de rôles en V1 : tout compte rattaché à un établissement peut tout y faire. »
- **Nouvelle FR-28 « Choisir l'établissement » :** un compte est rattaché à un ou plusieurs établissements ; le Responsable planning choisit celui dans lequel il travaille ; il ne voit et ne modifie jamais les données d'un établissement auquel il n'est pas rattaché ; avec un seul établissement, aucun choix n'est demandé.
- **§6 Coût :** « adapté à un seul utilisateur » → « adapté à quelques établissements sur une même installation ».
- **§8.2 :** « Plusieurs établissements ou plusieurs comptes » → « Fonctions de commercialisation : rôles, double authentification, récupération du mot de passe par courriel, journal d'audit des connexions, export et effacement des données d'un seul établissement, inscription en libre-service, facturation. Prévues dans un epic dédié, après la V1. »
- **§8.1 :** « FR-1 à FR-27 » → « FR-1 à FR-28 ».

### 4.2 Architecture (`architecture/…/ARCHITECTURE-SPINE.md`)

- **Nouvelle AD-19, isolation des établissements dans une base partagée :**
  - **Colonne :** `establishment_id` (non nul, clé étrangère) sur toute table métier sans exception, y compris `holiday_load` et `holiday_override`. Seules `account`, `auth_session`, `establishment` et `account_establishment` en sont dispensées. Un test sur les métadonnées SQLAlchemy le vérifie.
  - **Appartenance :** `account_establishment(account_id, establishment_id)`.
  - **Routes :** les routes métier sont sous `/api/establishments/{establishment_id}/…`. Une dépendance FastAPI vérifie l'appartenance (`404 ETABLISSEMENT_INTROUVABLE`, jamais 403). `GET /api/establishments` liste ceux du compte.
  - **Dépôts :** filtrage obligatoire par `establishment_id`. Une ligne d'un autre établissement est « introuvable », donc aucune référence ne peut viser un autre établissement. Un test d'API par ressource vérifie qu'un compte A ne lit ni n'écrit chez B.
  - **SPA :** l'établissement actif est dans l'URL (`/e/{id}/…`), jamais dans un état global ni dans la session serveur. Le dernier choisi est mémorisé dans le navigateur.
  - **Journaux :** chaque ligne d'une requête métier porte `establishment_id`.
- **AD-6 :** une génération à la fois **par établissement** (index unique partiel sur `generation_run(establishment_id)`). File unique : un seul processus solveur sur l'installation, les autres runs restent `en_attente` (« En file d'attente »).
- **AD-12 :** chargement une fois par `(établissement, pays, année)` ; corrections propres à chaque établissement.
- **AD-14 :** la sauvegarde et la restauration portent sur toute l'installation ; l'export et l'effacement d'un seul établissement relèvent de l'epic 8.
- **AD-16 :** titre « Accès : comptes, session en base ». Plusieurs comptes ; CLI `edt create-account` (Argon2id, `--reset`), `edt create-establishment <nom>`, `edt grant <compte> <établissement>`, `edt revoke …`. Pas de rôles en V1.
- **Diagramme ER :** `ACCOUNT ||--o{ ACCOUNT_ESTABLISHMENT`, `ESTABLISHMENT ||--o{ ACCOUNT_ESTABLISHMENT`, `ESTABLISHMENT ||--o{ PLANNING_MONTH`.
- **Deferred :** « Plusieurs établissements ou comptes… » → « Rôles, double authentification, courriel, audit, export et effacement par établissement → epic 8 » ; « PostgreSQL » à revoir au-delà d'une vingtaine d'établissements ou s'il faut plusieurs workers.
- **Frontmatter :** `binds` + FR-28.

### 4.3 Epics (`epics.md`)

- **Inventaire :** + FR28 ; NFR12 suit le §6 du PRD ; + AD-19 dans les « Additional Requirements » ; AD-6, AD-12 et AD-16 résumées à jour.
- **Epic 1 :** la description mentionne le choix de l'établissement ; FRs couverts : + FR28, + AD-19.
- **Nouvelle story 1.6 « Accéder à un ou plusieurs établissements »** (FR28, AD-19), avec ces critères :
  - la CLI (`create-establishment`, `grant`, `revoke`) ;
  - avec un seul établissement : entrée directe ;
  - avec plusieurs : le dernier utilisé ou une liste, et un menu dans la marque ;
  - sans établissement : page dédiée avec « Se déconnecter » ;
  - un compte non rattaché reçoit `404 ETABLISSEMENT_INTROUVABLE` ;
  - un test échoue si une table métier n'a pas `establishment_id`.

  Elle crée `establishment` (`name`) et `account_establishment`. `/` mène à `/e/{id}/mois`.
- **Story 2.1 :**
  - « stockées dans la table `establishment` » → « enregistrées sur l'établissement actif (créé en 1.6, avec son nom) » ;
  - le premier lancement devient « un établissement dont le pays n'est pas encore réglé » ;
  - nouveau critère : « Un autre établissement n'est jamais touché (AD-19). »
- **Nouvel epic 8 « Commercialiser »** (après l'epic 7) :
  - 8.1 Rôles et gestion des membres ;
  - 8.2 Double authentification (TOTP) ;
  - 8.3 Mot de passe oublié par courriel ;
  - 8.4 Journal d'audit des connexions ;
  - 8.5 Exporter et effacer les données d'un établissement.

  Hors de l'epic : inscription en libre-service et facturation. Les critères d'acceptation seront détaillés quand l'epic approchera.

### 4.4 UX (`ux-designs/…/EXPERIENCE.md`)

- **Navigation :** la marque au-dessus des deux entrées indique l'établissement actif. Avec plusieurs établissements, elle ouvre un menu pour en changer. Les pages vivent sous `/e/{id}/…` (deux onglets peuvent être sur deux établissements).
- **Surfaces :**
  - « Choix de l'établissement » : après la connexion si le compte en a plusieurs et n'en a jamais choisi, ou depuis le menu de la marque ;
  - « Aucun établissement » : message « Aucun établissement ne vous est encore ouvert. Contactez la personne qui gère l'application. » et « Se déconnecter ».
- **Marque d'établissement :** avec plusieurs établissements, c'est un bouton à chevron qui ouvre un `DropdownMenu` (l'actif est coché). Changer d'établissement ouvre sa page Mois de planification.
- **Premier lancement (tableau et flux 4) :** il se déclenche à l'entrée dans un établissement dont le pays n'est pas réglé (le nom est déjà saisi par l'exploitant).

### 4.5 Suivi

- `sprint-status.yaml` :
  - `epic-1` passe en `in-progress`, avec `1-6-accéder-à-un-ou-plusieurs-établissements: backlog` ;
  - ajout de `epic-8: backlog`, de ses stories `8-1` à `8-5` en `backlog`, et de `epic-8-retrospective: optional`.
- Kaneo (« Mon premier projet ») : une tâche 1.6 et des tâches 8.1 à 8.5, à faire.
- `deferred-work.md` : l'entrée commercialisation est marquée comme traitée ; l'entrée focus est tranchée (focus sur le `<h1>`, passe dans la spec 2.1).
- Spec 2.1 : reste en `draft`, à reprendre après la 1.6.
- `epic-2-context.md` : à régénérer (AD-19).

## 5. Transmission

**Portée : modérée.** Il faut réorganiser le backlog et mettre à jour les documents de planification. L'agent de développement exécute ensuite.

| Qui | Quoi |
|---|---|
| Claude (dans cette session) | Appliquer les modifications 4.1 à 4.5 aux documents, à sprint-status, à Kaneo et à `deferred-work.md`, puis committer |
| bmad-build | Story 1.6, puis reprise de la spec 2.1 |

**Critères de réussite :**
- les documents de planification ne mentionnent plus de « compte unique » ni d'« établissement unique » ;
- la story 1.6 est livrée avec ses tests d'isolation ;
- la spec 2.1 s'appuie sur l'établissement actif.
