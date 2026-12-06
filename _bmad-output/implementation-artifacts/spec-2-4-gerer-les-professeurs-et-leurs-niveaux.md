---
title: 'Story 2.4 : Gérer les professeurs et leurs niveaux'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_commit: '28117f20e931aca3a39b2d5f3f21626d267d7fb5'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-3-gerer-les-types-de-cours-et-leurs-horaires.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** L'onglet Professeurs n'affiche qu'un état vide. Le Responsable planning ne peut pas dire qui enseigne quels niveaux, ni combien d'heures par mois, alors que la génération en dépend (FR5, UX-DR13, UX-DR14, AD-14, NFR10).

**Approach:** Ajouter la table `teacher` et son API sur le modèle des salles et des types de cours : tri naturel, « Annuler » par restauration exacte. Ajouter un sélecteur de niveaux à trois états dans `EditableTable`. Un professeur est archivé, jamais supprimé, et l'exploitant dispose d'une commande d'anonymisation.

## Boundaries & Constraints

**Always:**
- Niveaux CECRL `A1`, `A2`, `B1`, `B2`, `C1`, `C2`, stockés dans cet ordre, sans doublon. Un niveau préféré est toujours autorisé : le serveur refuse le contraire (`NIVEAU_PREFERE_NON_AUTORISE`, `field: preferred_levels`).
- Le volume habituel est saisi en heures (virgule acceptée) et stocké en `planned_minutes` (AD-10).
- **Nom (décision de Julien) :** deux cellules obligatoires, Prénom et NOM, nettoyées des espaces, de 1 à 40 caractères chacune (`first_name`, `last_name`). Le tableau des professeurs (la fiche) montre le nom complet ; partout ailleurs, on affiche la forme courte prénom + initiale du nom (« Stéphane Z. » pour Stéphane Zweig).
- **Identifiant (décision de Julien) :** l'id technique est affiché « #57 » dans une colonne du tableau. Les homonymes sont permis, sans aucun refus de nom. Quand deux professeurs de l'établissement, archivés compris, partagent la même forme courte (comparée sans casse ni accents), chacun l'affiche suivie de son #id : « Stéphane Z. #4 » et « Stéphane Z. #9 ». Le serveur calcule cette forme et la renvoie (`display_name`) ; c'est la seule source pour les stories suivantes, et dans cette story elle sert aux Toasts.
- **Volume (décision de Julien) :** obligatoire, de 1 h à 200 h (`VOLUME_PROFESSEUR_INVALIDE`, `field: planned_minutes`).
- **Niveaux (décision de Julien) :** au moins un niveau autorisé (`NIVEAUX_PROFESSEUR_VIDES`, `field: allowed_levels`).
- **Réactivation (décision de Julien) :** dans la liste des archivés, le menu de la ligne propose « Réactiver ».
- Archiver un professeur passe par le menu de sa ligne (« ⋯ » › « Archiver »), sans confirmation, avec un Toast « Annuler ». Un professeur archivé n'est jamais supprimé (AD-14).
- La case « Afficher les archivés » montre, sous le tableau, les archivés en lecture seule avec la mention « (archivé) ».
- « Annuler » après la création d'un professeur supprime la ligne. Il n'a encore aucun historique, donc AD-14 n'est pas concerné.
- Onglet Professeurs : « terminé, N professeurs » dès qu'un professeur actif existe ; le compte ne porte que sur les actifs.
- Commande d'exploitation `edt teachers anonymize <établissement> <professeur>` : réservée à un professeur archivé ; prénom « Professeur », NOM « Anonymisé » (forme courte « Professeur A. », suivie du #id dès qu'il y en a deux) ; niveaux et volume sont conservés.
- Isolation par établissement (AD-19), comme pour les salles.

**Never:**
- Aucun champ de coordonnées : un test vérifie la liste exacte des colonnes (NFR10).
- Pas d'indisponibilités ni d'absences dans cette story (2.5 et 2.7).
- Pas de suppression d'un professeur par l'API, hors l'« Annuler » d'une création.

## I/O & Edge-Case Matrix

| Scénario | Entrée / état | Résultat |
|---|---|---|
| Création | Sophie MARTIN, A1 autorisé, B1 préféré, 32 h | 201 ; `display_name` « Sophie M. », tri naturel par NOM puis prénom |
| Préféré non autorisé | `preferred_levels: ["B2"]`, `allowed_levels: ["A1"]` | 422 `NIVEAU_PREFERE_NON_AUTORISE`, `field: preferred_levels` |
| Niveau inconnu | `"D1"` | 422 `NIVEAU_INVALIDE`, `field: allowed_levels` |
| Homonymes | deux « Stéphane Zweig », ou « Stéphane Zola » | 201 ; « Stéphane Z. #4 » et « Stéphane Z. #9 » |
| NOM vide | `last_name: "  "` | 422 `NOM_PROFESSEUR_INVALIDE`, `field: last_name` |
| Sans niveau | `allowed_levels: []` | 422 `NIVEAUX_PROFESSEUR_VIDES`, `field: allowed_levels` |
| Volume hors bornes | 0 h, 200,5 h ou vide | 422 `VOLUME_PROFESSEUR_INVALIDE`, `field: planned_minutes` |
| Archivage | `POST …/{id}/archive` | 200 ; absent de la liste par défaut, présent avec `?include_archived=true` |
| Annuler un archivage | `restore` avec l'état archivé en `expected` | professeur actif |
| Réactiver | `POST …/{id}/unarchive` | 200 ; de nouveau dans la liste par défaut |
| Anonymiser un actif | commande CLI | refus « archiver d'abord » |
| Autre établissement | id d'un professeur de B depuis A | 404 `RESSOURCE_INTROUVABLE` |

</frozen-after-approval>

## Code Map

- `spec-2-3-…md` (Implementation Notes et Review Triage Log) : modèle complet. Ne pas réintroduire les pièges corrigés : types stricts `StrictInt | StrictFloat` en entrée, `params.field` sur chaque refus, cohérence sans clignotement.
- `server/src/edt/domain/rooms.py`, `course_types.py`, `text.py` (`fold`, `natural_key`), `ports.py` (`NameTakenError`, `RestoreConflictError`), `codes.py`, `establishment.py` (`tab_statuses(settings, *, room_count, course_type_count)` : ajouter `teacher_count`, `TAB_TEACHERS` existe).
- `server/src/edt/adapters/db/models.py`, `repositories.py` (`SqlCourseTypeRepository`, `_lock_for_write`, `restore` avec `sqlite_sequence`), migration `0005_course_type.py` → `0006_teacher.py`. Tests à révision figée : `test_backup.py`, `test_backup_remote.py`, `test_establishments.py`.
- `server/src/edt/application/course_types.py`, `establishments.py` ; `web/course_types.py`, `web/app.py` ; `cli.py` (`_add_establishment_commands` : modèle de sous-commandes).
- `server/tests/test_course_types.py` : fixtures `lyon`, `deux_etablissements`, helpers `_refus`, `_refus_champ`.
- `app/src/features/establishment/EditableTable.tsx` : ajouter le genre `levels` (calqué sur `DaysCell`, `role="toolbar"`, un seul arrêt de tabulation) et une prop optionnelle de menu de ligne qui remplace le bouton Supprimer (`dropdown-menu.tsx` existe). Ne pas changer le comportement des salles ni des types de cours.
- `CourseTypesPanel.tsx`, `course-types-api.ts`, `CourseTypesPanel.test.tsx` : modèles du panneau, des hooks et des tests. `EstablishmentPage.tsx` : `TabsContent` « professeurs ».
- DESIGN.md : jetons `level-pill-off`, `level-pill-allowed`, `level-pill-preferred`.
- `i18n/fr.json`, `lib/format.ts` (`formatDuration`).

## Tasks & Acceptance

**Execution:**
- [x] `server/src/edt/domain/` (`teachers.py`, `ports.py`, `codes.py`, `establishment.py`), `i18n/fr.json` : règles, niveaux, forme courte avec #id en cas de doublon, codes, onglet.
- [x] `server/src/edt/adapters/db/` : `TeacherRow`, dépôt, migration `0006`.
- [x] `server/src/edt/application/teachers.py`, `establishments.py`, `web/teachers.py`, `web/app.py`, `cli.py` (`teachers list`, `teachers anonymize`) ; régénérer `app/src/api/schema.d.ts`.
- [x] `app/src/features/establishment/` : `EditableTable` (`levels`, menu de ligne), `TeachersPanel.tsx`, `teachers-api.ts`, `EstablishmentPage.tsx`.
- [x] Tests serveur : une ligne de la matrice par test, isolation A/B par route, `restore` (création, modification, archivage), colonnes de `teacher` (NFR10), CLI.
- [x] Tests SPA : cycle des pastilles à la souris et au clavier, saisie complète au clavier, Archiver puis Annuler, case « Afficher les archivés », onglet au niveau de la page, non-régression des salles et des types de cours.

**Acceptance Criteria:**
- Given un établissement réglé, when je saisis Sophie MARTIN au clavier seul (A1 et A2 autorisés, B1 préféré, 32 h), then la ligne est enregistrée avec son #id et l'onglet passe à « terminé, 1 professeur » ; when je l'archive, then le Toast dit « Sophie M. : archivage effectué. » avec « Annuler » (formulation sans accord de genre).
- Given une pastille B1 « préféré », when j'appuie sur `Espace`, then elle revient à « non autorisé », et son nom accessible l'annonce (« B1, non autorisé »).
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent.

## Implementation Notes

- **Stockage** : niveaux en texte « A1,B1 » dans l'ordre CECRL (préférés vides : `""`) ; `archived_at` nul = actif ; contraintes `CHECK` (noms non vides, au moins un niveau, volume 60–12 000 min) ; `AUTOINCREMENT` (l'id affiché n'est jamais réattribué).
- **Code ajouté hors liste** : `PRENOM_PROFESSEUR_INVALIDE` (`field: first_name`), pendant de `NOM_PROFESSEUR_INVALIDE`.
- **API** : `GET ?include_archived=true`, `POST`, `PUT /{id}`, `POST /{id}/archive`, `POST /{id}/unarchive`, `POST /{id}/restore {expected, previous}` (état complet, `archived` compris ; `previous` nul = Annuler une création, refusé si le professeur a changé depuis). Aucune route `DELETE`. Entrées strictes (`StrictStr`, `StrictInt | StrictFloat`).
- **`display_name`** : calculé par le service sur tous les professeurs de l'établissement (archivés compris), comparé par `fold` ; renvoyé par chaque réponse.
- **CLI** : `edt teachers list <établissement>` (archivés compris, forme affichée) et `edt teachers anonymize <établissement> <professeur>` (`57` ou `#57`) ; refus « l'archiver d'abord » pour un actif.
- **`EditableTable`** : genre `levels` (`LevelsCell`, barre d'outils à un arrêt, nom accessible « B1, préféré », pas d'`aria-pressed` pour un état à trois valeurs) ; prop `rowMenu` (menu « ⋯ » à la place du bouton Supprimer, l'action abandonne la saisie en cours de la ligne comme Supprimer) ; prop `columnOfField` (refus `allowed_levels`/`preferred_levels` → cellule Niveaux). `onDelete`/`deleteLabel` deviennent optionnels ; salles et types de cours inchangés.
- **SPA** : `levels.ts` (texte de saisie « A1,A2,B1* », cycle, nom accessible, classes `level-pill-*`), `input.ts` (`numberOf`, `hoursText`, `minutesOfHours`, partagés avec les types de cours). Archivés : requête `include_archived=true` seulement quand la case est cochée, tableau en lecture seule sous le tableau, menu « Réactiver ». Toasts « {display_name} : ajout / modification / archivage / réactivation effectué(e). » avec « Annuler ». Libellé de ligne accessible : « Sophie MARTIN #57 » (unique malgré les homonymes).
- Révision figée des tests passée à `0006`.

## Spec Change Log

## Review Triage Log

Itération 0 (trois couches : blind, edge-case, verification-gap).

| # | Constat | Verdict | Route | Preuve |
|---|---|---|---|---|
| 1 | Ouvrir le menu « ⋯ » enregistre la saisie en cours avant « Archiver » (3 couches) | medium | patch | `handleRowBlur` ne saute l'enregistrement que si le focus reste dans la ligne ; le menu Radix est dans un portail. |
| 2 | Aucun test SPA de l'abandon de saisie par une action de menu | medium | patch | Pré-vérifié (verification-gap) ; seul « Archiver puis Annuler » sans saisie existe. |
| 3 | « Annuler » après modification et après réactivation non testés côté SPA | medium | patch | Pré-vérifié ; inverser `expected`/`previous` ne casse aucun test. |
| 4 | `edt teachers list` sur établissement inconnu non testé | low | patch | Pré-vérifié ; correctif = un cas de test. |
| 5 | Corps de `restore` en types souples (`TeacherState`) | low | patch | `str`/`int`/`bool` non stricts dans `web/teachers.py` ; correction directe des annotations. |
| 6 | `_one` : `StopIteration` (500) si le professeur disparaît entre l'écriture et la relecture | low | patch | `next(...)` sans défaut ; correction directe. |
| 7 | Archivés en lecture seule avec l'aspect des pastilles éditables au lieu du « Badge de niveau » | low | patch | DESIGN.md l. 266 : `Badge` outline, étoile pour préféré. |
| 8 | Focus perdu après Archiver/Réactiver | medium | defer | Comportement préexistant d'`EditableTable` (même chose après Supprimer une salle). |
| 9 | L'anonymisation laisse le nom dans les sauvegardes distantes et les copies pré-migration | medium | defer | Rétention des sauvegardes préexistante (stories 1.4/1.5). |
| 10 | Annuler une création repose sur `updated_at == created_at` | low | rejet | Horloge réelle en µs, chaque écriture met `updated_at` à jour ; correctif = nouvelle colonne. |
| 11 | Annuler une réactivation remet `archived_at` à maintenant | low | rejet | La date d'archivage n'est affichée nulle part ; correctif = stocker la date dans l'état. |
| 12 | `anonymize` sans `--yes` ni trace | low | rejet | Réservée aux archivés, message de résultat explicite ; la spec fixe la commande. |
| 13 | `establishments` optionnel dans `TeacherService` | false | rejet | L'instance web n'appelle jamais les méthodes d'exploitation. |
| 14 | Base sans contrainte de longueur ni de format des niveaux | low | rejet | Même niveau de contraintes que les tables précédentes ; toute écriture passe par le domaine. |
| 15 | Barre de niveaux sans `Home`/`End` ; bordure rouge sur les pastilles « off » | low | rejet | Les flèches suffisent ; `NIVEAU_PREFERE_NON_AUTORISE` n'est pas atteignable depuis l'écran. |
| 16 | Case à cocher native | low | rejet | Aucun composant Checkbox partagé n'existe. |
| 17 | Annuler un archivage : ligne réaffichée seulement après relecture | low | rejet | Relecture immédiate (`onSettled`) ; `restore` ne renvoie pas de corps. |
| 18 | Autres tests SPA/serveur suggérés (Toast homonyme, `NIVEAUX_PROFESSEUR_VIDES` côté SPA, bornes 40 caractères, etc.) | low | rejet | Règles couvertes côté serveur ; affichage du code identique aux autres refus. |
| 19 | Renommage changeant le `display_name` d'un autre professeur, cache en retard | low | rejet | Liste relue à chaque écriture. |
| 20 | Statuts spec/sprint divergents ; `epic-2-context.md` modifié | false | rejet | Le sprint suit à l'étape 5 ; la phrase C-2 vient de la correction de cap, commitée à part. |
| 21 | Relectures coûteuses (`_one`, archivés filtrés côté client) | low | rejet | Quelques dizaines de professeurs par établissement. |
| 22 | Nom fait de caractères invisibles (U+200B) accepté | low | rejet | Cas improbable ; correctif = filtrage Unicode. |
| 23 | Archivage en échec après abandon de la saisie : saisie perdue | low | rejet | Même comportement que Supprimer (salles, types de cours). |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
