---
type: architecture-review
lens: rubric
target: ../ARCHITECTURE-SPINE.md
reviewed: 2026-11-29
sources: [ARCHITECTURE-SPINE.md, .memlog.md, prd.md]
---

# Relecture « grille » — Architecture Spine emploi du temps

## Verdict

Spine solide sur le cœur métier (domaine pur, vérificateur unique, deux chemins d'écriture, contrat OpenAPI généré, temps en minutes). Elle n'est **pas encore prête pour les epics** : l'enveloppe opérationnelle est à moitié décidée (dev local, mises à jour, restauration, ordonnancement de la sauvegarde, nom de domaine), plusieurs points de divergence réels restent ouverts (modèle de processus du serveur, stockage de session, syntaxe du catalogue i18n, définition des préférences), et trois AD (8, 11, 17) ne sont pas marquées [ADOPTED].

Gravités : **Bloquant** (deux agents divergeront à coup sûr ou une NFR est en jeu), **Majeur** (divergence probable), **Mineur** (clarté, hygiène).

---

## 1. Points de divergence fixés — et ceux qui manquent

### Bien fixés
- Frontière SPA/serveur (AD-1, AD-3, AD-4) : nette, et AD-3 est vérifiable en CI.
- Sens des dépendances (AD-2) : vérifiable par import-linter. Très bon.
- Écritures des affectations (AD-6), statut non stocké (AD-5), temps (AD-10), forme des erreurs (AD-9 + Conventions) : précis et applicables.
- Glossaire FR → code : évite la dérive de nommage entre agents. Très utile.

### Manquants

| # | Gravité | Point non fixé | Pourquoi deux unités divergeront | Correctif suggéré |
| --- | --- | --- | --- | --- |
| D-1 | **Bloquant** | **Modèle de processus du serveur web** (nombre de workers uvicorn) et **mécanisme du verrou « une génération à la fois »**. | AD-6 et AD-7 supposent implicitement un seul processus web : le PID du solveur (pour l'annulation), le verrou de génération et la règle « au démarrage, `en_cours` → `échouée` » cassent avec plusieurs workers. Un agent mettra `--workers 4`, un autre un verrou en mémoire. | Ajouter à AD-7 : « uvicorn avec **un seul worker** ; le solveur est lancé via `multiprocessing` (contexte `spawn`) par le cas d'usage ; le verrou est une ligne `generation_run` à l'état `en_attente`/`en_cours` protégée par un index unique partiel (une seule ligne active possible). » |
| D-2 | **Bloquant** | **Stockage de la session** (table serveur vs jeton signé), secret, durée. | AD-16 fixe le cookie mais pas son contenu. Un agent stockera un jeton signé (itsdangerous), un autre une table `auth_session`. Impossible d'invalider une session sans table. | Décider : « identifiant de session aléatoire (32 octets) dans le cookie, table `auth_session` (hash de l'identifiant, expiration) ; durée glissante `EDT_SESSION_TTL_HOURS` ». |
| D-3 | **Bloquant** | **Syntaxe des messages du catalogue** `i18n/fr.json` (interpolation, pluriels) et **typage des `params`** (qui met en forme les minutes, dates). | AD-9 partage le catalogue entre la SPA (`Intl`) et les exports (`babel`), mais ne dit pas comment `{param}` est interpolé ni comment un pluriel s'écrit. ICU MessageFormat côté SPA n'a pas d'équivalent direct dans `babel` : les deux rendus divergeront. Idem pour `params` « bruts » : `540` doit-il s'afficher « 9 h » ou « 540 » ? | Fixer : « placeholders `{nom}` simples, pas d'ICU ni de pluriel dans le catalogue ; le type d'un paramètre se lit à son suffixe (`*_minute` → heure, `*_minutes` → durée, `*_date` → date, `*_id` → résolu en nom par le client) ; un interpréteur unique par unité, testé sur le même jeu de cas. » |
| D-4 | **Majeur** | **Définition mesurable des préférences P-1..P-4** (P-4 : somme des écarts absolus ? écart max ? en minutes ?). | Le solveur (AD-8) et le test d'optimalité de FR-13 (« n'est battu par aucun planning ») doivent calculer la même métrique. Sans formule, la story solveur et la story « jeu de référence » ne s'accordent pas. | Ajouter une ligne par préférence dans AD-8 (ex. P-4 = Σ\|minutes affectées − `planned_minutes`\| ; P-2 = nombre de couples (groupe, professeur) distincts ; P-3 = minutes de trou entre séances d'un même jour ; P-1 = minutes hors niveau préféré), et placer ces fonctions dans `domain/` pour que le test les réutilise. |
| D-5 | **Majeur** | **Stabilité de la clé de séance** `(group_id, date, start_minute)` face aux allongements. | Si un allongement peut avancer le début, la clé change et l'affectation devient orpheline (`SEANCE_INEXISTANTE`). L'agent `domain/lessons` et l'agent solveur peuvent choisir différemment. | Ajouter à AD-11 : « un allongement ne modifie que `end_minute` ; `start_minute` est toujours l'heure fixe du type de cours ». |
| D-6 | **Majeur** | **La salle du groupe est-elle une « affectation » au sens d'AD-6 ?** | AD-11 met la salle sur `class_group`. L'édition d'un groupe (FR-9) pourrait la modifier hors des deux chemins d'AD-6, sans vérificateur ni verrou. | Préciser dans AD-6 : « `class_group.room_id` et `class_group.room_locked` sont des affectations : seuls les deux chemins d'AD-6 les écrivent ; le CRUD de groupe ne les expose pas ». |
| D-7 | **Majeur** | **Où sont produites les pistes de solution** (FR-16) ? | La carte place le diagnostic dans `adapters/solver`, mais FR-19 exige « les mêmes pistes » quand il n'y a aucun remplaçant, calculées hors solveur. Deux générateurs de pistes apparaîtront. | Placer la traduction cause → pistes dans `domain/diagnosis` (pur) ; `adapters/solver` ne rend que les littéraux d'hypothèse du noyau. |
| D-8 | **Majeur** | **Effet d'une absence saisie après génération** (FR-7). | Un agent désaffectera automatiquement les séances touchées, un autre laissera la violation C-2 apparaître. | Règle : « saisir une absence ne modifie jamais une affectation ; le vérificateur signale C-2, l'interface propose FR-19 ». |
| D-9 | Mineur | **Modifications de configuration pendant une génération.** AD-6 refuse les actions manuelles sur les affectations, mais pas l'édition des professeurs. | Comportement à la fin de génération indécis (écrire quand même ? refuser ?). | Écrire le résultat quand même ; AD-5 (empreinte + revérification) couvre le cas. Le dire. |
| D-10 | Mineur | **Contenu de l'empreinte** (AD-5). | Hash de quoi, sérialisé comment ? | « SHA-256 du `ProblemSnapshot` sérialisé en JSON canonique (clés triées), verrous exclus. » |

---

## 2. Les Rules empêchent-elles la divergence annoncée ? Sont-elles vérifiables ?

| AD | Applicable | Vérifiable | Remarque |
| --- | --- | --- | --- |
| AD-1 | oui | partiellement | « La SPA ne fait qu'afficher » n'est pas testable. Ajouter un contrôle simple : aucun code `C-[1-8]` ni calcul de chevauchement dans `app/src` hors affichage (revue + grep CI). |
| AD-2 | oui | **oui** (import-linter) | Exemplaire. Ajouter `weasyprint`, `xlsxwriter` → `adapters/exports/` seulement, `httpx` → `adapters/holidays/` seulement. |
| AD-3 | oui | **oui** (diff CI) | Exemplaire. |
| AD-4 | oui | partiellement | « Couvert par des tests unitaires par contrainte » : vérifiable si l'on exige un fichier de test par code `C-n` (contrôle CI trivial). |
| AD-5 | oui | oui (test d'intégration : modifier une donnée puis exporter → 422) | Bon. |
| AD-6 | oui | partiellement | Ajouter un contrat import-linter : seul `application/` (2 modules nommés) importe le dépôt d'affectations en écriture. |
| AD-7 | oui | oui | Voir D-1 : incomplet sans le modèle de processus. Le délai 110 s laisse 10 s pour écrire et vérifier : cohérent avec la NFR de 2 min, à condition que l'attente en file (`en_attente`) soit nulle, ce qu'assure le verrou unique. |
| AD-8 | **non entièrement** | **non** | (a) « on fige sa valeur optimale (ou la meilleure trouvée) » contredit FR-13 (« n'est battu par aucun ») : sans optimalité prouvée à chaque niveau, le test de FR-13 peut échouer. Dire que FR-13 n'est garanti que si CP-SAT prouve l'optimalité dans le budget, et que le jeu de référence doit la prouver. (b) « Réduit à un ensemble minimal » : `SufficientAssumptionsForInfeasibility` de CP-SAT ne garantit pas la minimalité ; il faut une minimisation par suppression (re-résolutions) et un budget de temps pour elle. Le dire, sinon FR-15 n'est pas tenu. (c) Voir D-4. (d) **Non marquée [ADOPTED]** : le memlog indique « proposé et retenu dans la spine », pas validé par Julien. |
| AD-9 | oui | partiellement | Voir D-3. Ajouter un test CI : tout `code` émis par le serveur (énumération Python) existe dans `fr.json`. |
| AD-10 | oui | oui (types Pydantic `int`, pas de `time`) | Bon. |
| AD-11 | oui | oui | Voir D-5, D-6. **Non marquée [ADOPTED].** |
| AD-12 | oui | oui (test : génération sans réseau, par ex. socket bloqué) | Pour la France, l'API demande une **zone** (`metropole`, `alsace-moselle`, DOM…) : à fixer (attribut de l'établissement ou `metropole` par défaut). |
| AD-13 | oui | oui | Bon. |
| AD-14 | oui | partiellement | Voir §5 (sauvegarde). |
| AD-15 | oui | partiellement | « Deux services » contredit la présence d'un script de sauvegarde planifié (qui le lance ?). Voir §5. |
| AD-16 | oui | oui (test : parcourir toutes les routes de l'app FastAPI, chacune sauf login rend 401 sans cookie) | Voir D-2. Manque la protection contre la force brute sur `/api/auth/login` (application publique, un seul compte) : limiter les tentatives. |
| AD-17 | oui | partiellement | Vérifiable en interdisant `zustand`, `redux`, `jotai` dans `package.json` et `fetch(` hors `src/api` (règle oxlint). **Non marquée [ADOPTED].** L'annulation par action inverse doit restaurer aussi l'état de verrou antérieur et peut être refusée par le vérificateur : le préciser. |

---

## 3. Deferred : un report permet-il une divergence ?

| Sujet différé | Risque de divergence | Avis |
| --- | --- | --- |
| Mise en page des exports | Non (AD-13 fixe le modèle de vue) | OK. |
| Contenu de `fr.json` | Non, **si** la syntaxe est fixée (D-3) | OK après D-3. |
| Algorithme des allongements | **Oui partiellement** : la clé de séance en dépend (D-5) et la règle « semaine d'abord » doit être déterministe à l'identique entre recalculs. | Garder différé, mais sortir « seul `end_minute` change » et « ordre déterministe (date puis heure) » dans AD-11. |
| Réglage du solveur | Non | OK. |
| Hébergeur S3 | **Oui sur un point** : la contrainte **UE** (RGPD) et le chiffrement ne sont pas fixés. Un choix hors UE violerait le PRD §6. | Garder le choix différé, mais ajouter à AD-14 : « bucket en région UE, sauvegarde chiffrée côté client ». |
| Supervision | Non | OK, mais ajouter un `GET /api/health` (non authentifié) pour le healthcheck Docker. |
| Multi-établissements, saisie profs, PostgreSQL | Non | OK. |
| **Dépôt Git dédié et CI** | **Oui** : AD-2, AD-3 et les conventions de tests reposent sur une CI non choisie. Ce n'est pas un report, c'est un **préalable**. | Décider maintenant : GitHub Actions, dépôt `emploi-du-temps` à la racine `bmad project/`. À la place, en faire une story 0 explicite. |

---

## 4. Technologies : sont-elles actuelles ?

Le memlog indique des vérifications web au 2026-11-29 ; je ne les ai pas refaites. Points d'attention :

| Élément | Avis |
| --- | --- |
| **Node.js 24 LTS** | Au 29/11/2026, Node 24 est passé en *Maintenance LTS* (octobre 2026) et **Node 26 est l'Active LTS**. Vite 8 et React Router 8 acceptent les deux. Suggestion : Node 26 LTS, ou justifier 24. Mineur. |
| **TypeScript 7.0** | Version native (portage Go). Vérifier que `openapi-typescript` 7 et la chaîne Vite/oxlint fonctionnent avec, et quel binaire la CI appelle (`tsc` ou `tsgo`). Sinon, figer TS 6.x. Mineur. |
| Python 3.13 | Justifié par les wheels d'ortools 9.15 (3.14 est la version courante). OK, à revoir à la prochaine version d'ortools. |
| ortools 9.15, FastAPI 0.163, SQLAlchemy 2.1, WeasyPrint 70, Caddy 2.11, XlsxWriter 3.2 | Cohérents avec le memlog. WeasyPrint sur ARM demande Pango dans l'image : à prévoir dans le Dockerfile. |
| Nager.Date v4 | Bonne anticipation de la fin de la v3 (31/01/2027). |
| Versions « courantes, figées par `uv.lock` » | Acceptable : le lockfile fige. |

---

## 5. Couverture du PRD et enveloppe opérationnelle

### Capacités du PRD
Toutes les FR sont présentes dans `binds` et dans la carte. Trous de couverture fonctionnelle :
- **FR-7** (absence après génération → remplacement) : flux non fixé (D-8).
- **FR-13** (optimalité vérifiable) : AD-8 ne la garantit pas (§2).
- **FR-15** (minimalité) : méthode non garantie (§2).
- **FR-2** (incohérence volume/horaires) et **FR-17** (heures manquantes chiffrées) : couverts implicitement par `domain/lessons` + codes AD-9. OK.
- **NFR performance « affichage et exports < 5 s »** : AD-5 relance le vérificateur à chaque lecture ; non mesuré. Ajouter ce cas au jeu de référence.

### Enveloppe opérationnelle

| Dimension | État | Gravité | Correctif |
| --- | --- | --- | --- |
| **Dev local vs prod** | **Absent.** Rien sur la façon de lancer la SPA et l'API en local. Risque : un agent ajoute CORS, un autre un proxy ; le cookie `Secure; SameSite=Strict` doit fonctionner en local. | **Bloquant** | Règle : « en dev, Vite (`server.proxy`) relaie `/api` vers uvicorn sur `localhost` : même origine, **aucun middleware CORS** ; `EDT_ENV=dev|prod` ; `localhost` est un contexte sûr, donc `Secure` fonctionne. Base SQLite locale dans `server/var/`. » |
| **Environnements** | Non dit (y a-t-il une préproduction ?). | Mineur | Dire « deux environnements : dev local et prod ; pas de préproduction en V1 ». |
| **Construction et livraison des mises à jour** | **Absent.** Où l'image multi-arch est-elle construite, poussée (registre ?), comment la prod se met à jour, comment revenir en arrière ? | **Bloquant** | « La CI construit l'image `linux/arm64,amd64` à chaque tag et la pousse sur GHCR ; la prod fait `docker compose pull && up -d` ; retour arrière = tag précédent **plus** restauration de la sauvegarde si une migration a tourné. » |
| **Migrations au démarrage** | Décidé (AD-14), mais sans filet. | Majeur | « Avant toute migration, le serveur fait une copie `backup` locale horodatée ; une migration est toujours *forward-only*. » |
| **Ordonnancement de la sauvegarde** | Contradiction : AD-15 fixe deux services, AD-14 une sauvegarde quotidienne, la seed mentionne un script. Qui le lance ? cron de l'hôte, tâche dans `server`, troisième service ? | **Bloquant** | Choisir, par ex. : « tâche planifiée **dans le processus `server`** (APScheduler ou boucle asyncio) à heure fixe `EDT_BACKUP_HOUR` » — ou un 3e service `backup`, et corriger AD-15. |
| **Restauration** | **Absente.** Une sauvegarde jamais restaurée n'est pas une sauvegarde (NFR durabilité). | Majeur | « Commande `edt restore <objet>` documentée ; test CI qui sauvegarde puis restaure une base de test. » |
| **Sauvegarde : UE, chiffrement, secrets** | Non fixé (voir §3). | Majeur | Bucket UE, chiffrement côté client, identifiants via `EDT_BACKUP_*`. |
| **Nom de domaine / DNS** | **Absent.** Let's Encrypt exige un nom de domaine pointant vers le serveur. | Majeur | Question ouverte explicite : « quel domaine (sous-domaine de l'Alliance, DNS gratuit type DuckDNS) ? » ; variable `EDT_DOMAIN` lue par Caddy. |
| **Service de la SPA** | FastAPI sert `/` : la règle de repli (toute route non `/api` → `index.html`, pour React Router) et l'exclusion des fichiers statiques de l'authentification ne sont pas dites. | Mineur | L'ajouter à AD-15. |
| **Opérations : création du compte, mot de passe oublié, journaux** | Création par CLI décidée ; réinitialisation non dite ; rotation des journaux Docker non dite. | Mineur | « `edt set-password` ; pilote `json-file` avec `max-size` dans `compose.yaml`. » |
| **Risque hébergeur** | Oracle ARM : création d'instance difficile en UE (memlog). Plan B existant. | Mineur | OK ; préciser le critère de bascule vers le plan B (par ex. instance non obtenue en une semaine). |
| **Mises à jour de sécurité** (image de base, dépendances) | Non dit. | Mineur | Dependabot/Renovate sur `uv.lock`, `package-lock` et l'image de base. |

---

## 6. Superflu (pas un invariant)

- **Police de l'interface** (Conventions) : la pile `font-family` relève de DESIGN.md. Ne garder que l'invariant de licence : « aucun fichier Aptos servi ni commité ».
- **AD-15, « compte en paiement à l'usage pour éviter la récupération »** : détail d'exploitation utile, mais pas une règle de code ; il irait mieux dans une note de déploiement.
- **Intervalle de polling de 2 s** (AD-7) : réglage, pas invariant ; à garder seulement si une story serveur en dépend (limitation de débit). Acceptable.
- **Données personnelles** (Conventions) : c'est un vrai invariant RGPD, à garder. Le passer en AD vérifiable (liste blanche de colonnes de `teacher` et `absence`, test de schéma) le rendrait plus fort.

## 7. Hygiène

- **AD-8, AD-11 et AD-17 sans [ADOPTED]** : soit les faire valider par Julien, soit les marquer [PROPOSED] pour que les agents sachent qu'elles peuvent bouger.
- Les mots « Rule : » et « Rule: » sont typographiés différemment selon les AD (détail).
- Le diagramme du paradigme ne montre pas `application → ports` ni `domain/diagnosis` (voir D-7).

## 8. Priorités de correction

1. Enveloppe opérationnelle : dev local (proxy Vite, pas de CORS), livraison (CI → GHCR → `compose pull`), ordonnancement de la sauvegarde, restauration, nom de domaine.
2. D-1 (un seul worker, verrou de génération en base) et D-2 (stockage de session).
3. D-3 (syntaxe du catalogue et typage des `params`).
4. AD-8 : formules des préférences, garantie d'optimalité, méthode de minimisation du noyau ; validation par Julien.
5. D-5 à D-8, puis les points mineurs.
