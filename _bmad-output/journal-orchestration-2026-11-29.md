---
title: "Journal d'orchestration — session du 2026-11-29"
created: 2026-11-29
---

# Journal d'orchestration : session du 2026-11-29

Ce document résume la première session de travail, pour reprendre sans perte dans une nouvelle conversation. Les décisions produit détaillées se trouvent dans les livrables BMAD listés plus bas.

## 1. Livrables produits

| Étape BMAD | Statut | Fichiers |
|---|---|---|
| Brief produit | final | `_bmad-output/planning-artifacts/briefs/brief-emploi-du-temps-2026-11-29/` (`brief.md`, `addendum.md`, `.memlog.md`) |
| PRD | final | `_bmad-output/planning-artifacts/prds/prd-emploi-du-temps-2026-11-29/` (`prd.md`, `addendum.md`, `.memlog.md`, `review-rubric.md`, `reconcile-brief.md`) |
| UX | à faire | `/bmad-ux` |
| Architecture | à faire | `/bmad-architecture` |
| Epics et stories | à faire | `/bmad-create-epics-and-stories`, puis report dans Kaneo |

Le **PRD fait référence**. Le brief porte une note finale qui signale les trois points sur lesquels il a été dépassé.

## 2. Configuration de BMAD (v6.12.4)

- **Problème corrigé :** l'installateur avait enregistré « Enter » comme réponse à toutes les questions. Les réglages ont été redéfinis dans les fichiers qui ne sont jamais écrasés :
  - `_bmad/custom/config.toml` : `project_name = "emploi du temps"`, `document_output_language = "French"`, `output_folder = _bmad-output`, `planning_artifacts` et `implementation_artifacts` sous `_bmad-output/`.
  - `_bmad/custom/config.user.toml` : `user_name = "Julien"`, `communication_language = "French"`.
- **Skills installés pour Claude Code** dans `.claude/skills/` (29 skills), avec la commande :
  `npx bmad-method install --modules bmm --tools claude-code --action update ... --yes`
- **Dossiers :** le modèle React + Vite + TypeScript a été renommé de `Enter/` en `app/`. Un dossier `Enter/` **vide**, recréé par l'installateur, reste à supprimer.
- **Git :** le dossier `bmad project` se trouve dans un dépôt Git dont la racine est `C:\Users\User`, c'est-à-dire tout le dossier utilisateur. Il faudra créer un dépôt propre au projet avant de connecter GitHub.

## 3. Kaneo (via MCP)

- **Espace de travail :** « Projet premier » (`tZdXBXyTwJrzHQfzZeKIfnXEnFJ5ewnW`).
- **Projet :** « Mon premier projet », slug `MPP` (`li590xdhnv30ut6h3teydrxo`).
- **Colonnes conservées, choix de Julien :** To Do (`to-do`), In Progress (`in-progress`), In Review (`in-review`), Done (`done`, colonne finale). Le MCP ne permet pas de créer ni de renommer des colonnes.
- **Labels créés :**

  | Label | Couleur | ID |
  |---|---|---|
  | epic | #7C3AED | `jilyg3zo4m1pndgvfhyz0c68` |
  | story | #2563EB | `amdqm0i9xtwsiizxvs929kyr` |
  | feature | #059669 | `d542t8m1exbojupepgod9ng1` |
  | bug | #DC2626 | `gxxhibaxloxpappoheuunums` |
  | architecture | #0891B2 | `uhde9rbu0kyxa0blh9v27p24` |
  | documentation | #64748B | `vplgpfsii5agt39b6o0zc1s7` |
  | blocked | #EA580C | `mld1oyp2fjiltgsqtw75fdxv` |
  | ai-ready | #DB2777 | `y01zbxjod5ms4yvf92fhpaoe` |

- **Conventions de tickets :**
  - Comme il n'y a pas de colonnes Analyse ou Prêt, tout arrive dans To Do. Le label `ai-ready` signale une story prête : critères d'acceptation vérifiables, aucune question ouverte. Le label `blocked` indique toujours ce qui bloque.
  - Chaque story est reliée à son epic par une relation `subtask`.
  - Format d'une story : « En tant que… je veux… afin de… », puis les critères d'acceptation en cases à cocher, les notes techniques et ce qui est hors périmètre.
- **Données existantes à ne pas toucher :** les tâches de démarrage MPP-1 à MPP-4, et MPP-5 (créée par Julien).
- **Tickets d'essai à supprimer ou remplacer**, avec l'accord de Julien, après l'étape epics et stories :
  - MPP-6 `[ESSAI][EPIC]` (`vwl7sqxz611cglxscci9ufzt`) ;
  - MPP-7 (`ue297tgutlwtr9fzpfxcfltd`) ;
  - MPP-8 (`n53vuot0pbwcnq8b5m2egvuh`).
- **Règle :** ne rien supprimer et toujours attendre l'autorisation de Julien avant de modifier Kaneo.

## 4. Ce qu'il faut retenir du produit

Le détail est dans le PRD.

- **Le produit :** une application web qui affecte à chaque séance **un professeur et une salle**. Les horaires sont fixés par le type de cours.
- **Le calendrier :** il est **mensuel et indépendant** d'un mois à l'autre. Tous les types de cours du mois, matin et soir, sont calculés ensemble.
- **Les règles :** 8 contraintes strictes (C-1 à C-8), et 4 préférences classées par priorité : P-4, puis P-2, P-3 et P-1.
- **Ce que le produit ne gère pas :** ni la capacité ni les équipements des salles. Il y a un seul compte, et les données sont hébergées dans l'Union européenne, avec HTTPS par certificat gratuit.
- **Les jours fériés :** ils sont chargés automatiquement selon le pays, depuis une source fiable, et peuvent être corrigés à la main.

## 5. Reprendre le travail

- Ouvrir une **nouvelle conversation** Claude Code dans `C:\Users\User\Desktop\bmad project`.
- Lancer l'étape suivante : `/bmad-ux` (recommandée), puis `/bmad-architecture`.
- Cette conversation reste accessible avec `/resume` dans Claude Code, ou avec `claude --resume` dans un terminal.

## 6. Mise à jour du 2026-11-29 (fin de journée)

- **UX, architecture, epics et stories finalisés** : `ux-designs/ux-emploi-du-temps-2026-11-29/`, `architecture/architecture-emploi-du-temps-2026-11-29/`, `epics.md` (7 epics, 33 stories).
- **Kaneo** : epics MPP-9 à MPP-15 (label `epic`), stories MPP-16 à MPP-48 (label `story`, relation `subtask` vers leur epic). `ai-ready` sur 29 stories ; absent sur 3.6, 4.3 et 4.6 (décision à prendre dans la story) ; 5.4 porte `blocked` (attend l'exemple Excel). Identifiants : `_bmad-output/kaneo-ids-2026-11-29.txt`.
- **Écart constaté** : MPP-6, 7 et 8 ont été supprimés par Julien. MPP-1, 2, 4 et 5 ont disparu aussi, sans qu'aucune session Claude de la machine ait appelé de suppression : la suppression s'est faite dans l'interface de Kaneo. Les tâches de démarrage ont été recréées à l'identique : MPP-49 (ex-MPP-1), MPP-50 (ex-MPP-2), MPP-51 (ex-MPP-4). MPP-5 n'est pas recréé : Julien ne se souvient pas de son contenu, et rien dans la planification n'en dépendait.
- **Étapes suivantes** : `/bmad-sprint-planning`, puis `/bmad-build` sur la story 1.1 (MPP-16), qui crée le dépôt Git dédié.

## 7. Point d'étape du 2026-12-07 (soir)

- **Epic 1** : terminé (stories 1.1 à 1.6).
- **Epic 2** (en cours) : 2.1 à 2.9 terminées et validées, dont la 2.7 « Saisir les congés et les absences d'un professeur » (commit `f68240a`, done `e5711b5`). Ordre restant : **2.11 → 2.10**.
- **GitHub** : `main` poussé sur `origin` (`JUJU-technopedago/ProjetEDT`) le 2026-12-07 après la validation de la 2.7.
- **Décisions de Julien du jour** :
  - story 2.7 : deux absences d'un même professeur ne peuvent pas se chevaucher ; anonymiser un professeur supprime ses absences ; un professeur archivé garde des absences modifiables ;
  - nouvelle story **2.11 « Choisir le format de saisie des dates »** (Kaneo `g1puof6wcd7hvrji7zwpuu5o`) : réglage d'établissement JJ/MM/AAAA (par défaut) ou AAAA/MM/JJ, pour la saisie seulement (l'affichage « mer. 10 mars » ne change pas) ; champ à trois cases jour / mois / année avec saut de case automatique, flèches et collage souple, plus un bouton calendrier.
- **Où on s'est arrêté** : spec 2.11 rédigée, toutes les questions tranchées, **en attente d'approbation** (`implementation-artifacts/spec-2-11-choisir-le-format-de-saisie-des-dates.md`, statut `draft`). Contexte de l'epic 2 recompilé (`bf2b089`). sprint-status et Kaneo : 2.11 encore en backlog / to-do.
- **Reprendre** : relancer `/bmad-build` sur la story 2.11. La spec en `draft` est reprise à l'étape de planification : relire, puis répondre « approuver et continuer ».
- **Reporté** (`implementation-artifacts/deferred-work.md`) : vérifier dans un vrai navigateur que le Toast « Annuler » reste cliquable au-dessus d'un `Sheet`.

## 8. Point d'étape du 2026-12-09 (soir)

- **Story 2.11 « Choisir le format de saisie des dates »** : terminée et validée (commit `3b5f334`, done `049fa1b` ; Kaneo done, sprint-status done).
  - Réglage d'établissement `date_input_format` (JJ/MM/AAAA par défaut, ou AAAA/MM/JJ), migration `0011`.
  - Champ de date à trois cases avec bouton calendrier, à la place des quatre champs natifs (absences, jours fériés).
- **Décision de Julien après la revue** : la saisie tactile est exigée. Sur tablette et téléphone, toucher une case ouvre le clavier numérique virtuel.
- **Revue** : 21 constats, 10 corrigés et 11 écartés (raisons dans le Review Triage Log de la spec).
- **Vérification** : 765 tests serveur, 368 tests SPA, lint, typecheck, build, contrats d'imports et d'API, tous passés.
- **À essayer** : la saisie au doigt sur une vraie tablette. Elle n'a été testée qu'en simulation, et les claviers Android peuvent se comporter différemment.
- **GitHub** : `main` a 5 commits d'avance sur `origin`, pas encore poussés. Le push est à demander à la reprise.
- **Reprendre** : story **2.10 « Gérer les jours travaillés exceptionnels »** (Kaneo `bwm4q2c0ryeequ0bpc0v1t5w`) avec `/bmad-build`. C'est la dernière story de l'epic 2, et elle bloque l'epic 4.
