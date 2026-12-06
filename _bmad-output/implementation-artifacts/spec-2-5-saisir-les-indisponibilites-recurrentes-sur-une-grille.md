---
title: 'Story 2.5 : Saisir les indisponibilités récurrentes sur une grille'
type: 'feature'
created: '2026-12-06'
status: 'ready-for-dev'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-2-4-gerer-les-professeurs-et-leurs-niveaux.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Un professeur est disponible par défaut, mais rien ne permet de dire quand il ne peut jamais enseigner. La génération en a besoin (FR6, UX-DR15, UX-DR36).

**Approach:** Ajouter la table `weekly_unavailability`, liée au professeur, et une grille de la semaine dans un `Sheet` ouvert depuis la ligne du professeur. La grille est enregistrée explicitement, en remplaçant d'un coup toutes les plages du professeur. La ligne affiche un résumé.

## Boundaries & Constraints

**Always:**
- Grille : lundi à samedi (jours ISO 1–6), de 7 h à 22 h (`420` à `1320`), par cellules de 30 min (30 lignes). Le pas est une constante unique côté serveur et côté SPA (`UNAVAILABILITY_STEP_MINUTES = 30`) : la story suivante le rendra réglable (30 min ou 1 h). Cellule cochée = indisponible (`unavailability-cell-on`), vide = disponible (`unavailability-cell-off`). Trait plus marqué aux heures pleines.
- Stockage : une ligne par plage continue `(teacher_id, weekday, start_minute, end_minute)`, minutes entières, multiples de 30, bornes 420–1320, `end > start`. Le serveur fusionne les plages qui se touchent ou se recouvrent et les trie par jour, puis par début.
- `PUT /api/establishments/{id}/teachers/{teacher_id}/unavailability` remplace toutes les plages du professeur. Il renvoie le professeur à jour. Un refus est `422 INDISPONIBILITE_INVALIDE` avec `params.field` et l'index de la plage fautive. Chaque `TeacherResponse` porte `weekly_unavailability` (plages triées).
- Résumé dans une colonne « Indisponibilités » du tableau : « Toujours disponible » sans plage ; sinon « Indisponible : mar. 9 h–12 h, jeu. 14 h–16 h », puis « + N » s'il y a plus de deux plages. Le résumé est formaté par `Intl` (`formatTime`, jour abrégé). Le bouton « Indisponibilités » de la ligne ouvre le `Sheet`.
- Le `Sheet` a pour titre « Indisponibilités de {display_name} ». Les horaires de tous les types de cours y sont hachurés en repère : une cellule est hachurée si elle recoupe un créneau.
- **Souris, glisser en zone (décision de Julien) :** glisser dessine un rectangle entre la cellule de départ et la cellule sous le pointeur, sur plusieurs jours et plusieurs heures. Toutes les cellules du rectangle prennent l'inverse de l'état de la cellule de départ : elles sont grisées (indisponibles) si le départ est vide, vidées s'il est coché. Pendant le geste, le rectangle s'affiche en aperçu ; il est appliqué au relâchement, et `Échap` pendant le geste l'abandonne. Un clic n'agit que sur une cellule.
- Clavier : une seule tabulation entre dans la grille. Les flèches déplacent la cellule active ; `Espace` coche ou décoche. `Maj`+flèches étend une sélection rectangulaire depuis la cellule de départ, puis `Espace` donne à toute la sélection l'inverse de l'état de la cellule active (même règle que le glisser). Chaque cellule est annoncée « Mardi 9 h–9 h 30, indisponible » ou « …, disponible ».
- « Copier le lundi sur toute la semaine » remplace mardi–samedi par le lundi. « Tout effacer » vide la grille. Ces deux actions agissent sur la saisie, qui n'est écrite qu'au clic sur « Enregistrer ».
- Fermer le `Sheet` avec des modifications non enregistrées ouvre un `AlertDialog` : « Fermer sans enregistrer ? » avec « Continuer la saisie » et « Fermer sans enregistrer ».
- **Enregistrer (décision de Julien) :** met la ligne à jour, ferme le `Sheet` et affiche un Toast « {display_name} : indisponibilités enregistrées. », **sans « Annuler »** (enregistrement explicite).
- Enregistrer des indisponibilités compte comme une modification du professeur (`updated_at`) : « Annuler » sa création est ensuite refusé, et son état complet de « Annuler » (2.4) n'inclut pas les plages.
- Les professeurs archivés affichent leur résumé en lecture seule, sans bouton. L'anonymisation garde les plages. Le `PUT` sur un archivé est refusé (`404 RESSOURCE_INTROUVABLE`, comme pour un professeur inconnu).
- Isolation par établissement (AD-19). Suppression en cascade avec le professeur, utilisée seulement par l'« Annuler » d'une création.

**Never:**
- Pas d'absences datées (2.7), pas de copie vers `month_unavailability` (epic 3).
- Aucun calcul de règle dans la SPA : fusion et validation côté serveur. La SPA envoie les cellules cochées regroupées en plages.

## I/O & Edge-Case Matrix

| Scénario | Entrée / état | Résultat | Erreur |
|---|---|---|---|
| Sans plage | professeur créé | `weekly_unavailability: []`, résumé « Toujours disponible » | — |
| Enregistrer | mar. 540–600 et 600–720, jeu. 840–960 | 200 ; plages `[(2,540,720),(4,840,960)]` ; « Indisponible : mar. 9 h–12 h, jeu. 14 h–16 h » | — |
| Plus de deux plages | 4 plages | résumé des deux premières puis « + 2 » | — |
| Tout effacer | `[]` | 200, plus aucune ligne en base | — |
| Hors bornes | `start_minute: 390` ou `end_minute: 1350` | 422 | `INDISPONIBILITE_INVALIDE`, `field` |
| Hors pas | `start_minute: 545` | 422 | idem |
| Fin ≤ début | `600 → 600` | 422 | idem |
| Dimanche | `weekday: 7` | 422 | idem, `field: weekday` |
| Archivé | `PUT` | 404 | `RESSOURCE_INTROUVABLE` |
| Autre établissement | professeur de B depuis A | 404 | `RESSOURCE_INTROUVABLE` |
| Annuler une création après saisie | plages enregistrées puis `restore` `previous: null` | 422 | `ANNULATION_IMPOSSIBLE` |

</frozen-after-approval>

## Code Map

- `spec-2-4-…md` (Implementation Notes, Review Triage Log) : modèle complet, à ne pas régresser (types stricts, `params.field`, menu de ligne, `display_name`).
- `server/src/edt/domain/teachers.py` (validations, `FIELD_*`), `ports.py` (`Teacher`, `TeacherRepository`), `codes.py`. Les règles et la fusion des plages vont dans un nouveau module `domain/unavailability.py`.
- `server/src/edt/adapters/db/models.py`, `repositories.py` (`SqlTeacherRepository`, `_lock_for_write`, `_own`). Nouvelle migration `0007_weekly_unavailability.py`, avec `ondelete=CASCADE` vers `teacher` et `establishment_id` non nul. Faire passer les tests à révision figée à `0007` (`test_backup.py`, `test_backup_remote.py`, `test_establishments.py`).
- `server/src/edt/application/teachers.py`, `web/teachers.py` (`TeacherResponse` + `weekly_unavailability`, nouvelle route), puis régénérer `app/src/api/schema.d.ts`.
- `server/tests/test_teachers.py` : fixtures `lyon`, `deux_etablissements`, helpers `_refus_champ`, `_ajouter`. Les nouveaux tests vont dans `test_unavailability.py`.
- `app/src/components/ui/sheet.tsx`, `alert-dialog.tsx` et `overlay-stack.tsx` (un seul `Sheet`, seul un `AlertDialog` par-dessus), `badge.tsx`.
- `app/src/features/establishment/TeachersPanel.tsx` (colonne `display` avec `render`, `ArchivedTable`), `teachers-api.ts` (mettre le professeur renvoyé dans le cache, relire), `course-types-api.ts` (`useCourseTypes` pour les hachures), `lib/format.ts` (`formatTime`, `formatWeekday` : ajouter le style abrégé « mar. »).
- Grille : nouveau composant `UnavailabilityGrid.tsx` (testable seul). La logique pure (plages ↔ cellules, rectangle, copie du lundi) va dans `unavailability.ts`.
- DESIGN.md l. 30–31, 178–184, 210–211, 268 : jetons `unavailability-cell-*` à ajouter au thème s'ils manquent. Hachures en motif CSS, jamais seule porteuse d'information (texte accessible « horaire de cours »).
- `i18n/fr.json` : libellés et nouveau code.

## Tasks & Acceptance

**Execution:**
- [ ] `server/src/edt/domain/` : `unavailability.py` (constante de pas, validation, fusion, tri), code `INDISPONIBILITE_INVALIDE` ; `i18n/fr.json`.
- [ ] `server/src/edt/adapters/db/` : `WeeklyUnavailabilityRow`, dépôt (`replace_unavailability`, lecture groupée avec `list`), migration `0007`.
- [ ] `server/src/edt/application/teachers.py`, `web/teachers.py` ; régénérer `schema.d.ts`.
- [ ] `app/src/features/establishment/` : `unavailability.ts`, `UnavailabilityGrid.tsx`, `UnavailabilitySheet.tsx`, colonne et bouton dans `TeachersPanel.tsx`, mutation dans `teachers-api.ts` ; `lib/format.ts`.
- [ ] Tests serveur : une ligne de la matrice par test, isolation, colonnes exactes de `weekly_unavailability`, cascade.
- [ ] Tests SPA : glisser en zone (rectangle sur plusieurs jours qui coche, puis qui décoche ; aperçu ; `Échap` pendant le geste), clic seul, clavier (flèches, `Espace`, `Maj`+flèches), nom accessible des cellules, copie du lundi, tout effacer, confirmation à la fermeture, Enregistrer → résumé et Toast, hachures, archivés en lecture seule ; tests de `unavailability.ts`.

**Acceptance Criteria:**
- Given Sophie MARTIN sans indisponibilité, when j'ouvre « Indisponibilités », coche au clavier mardi 9 h–12 h et enregistre, then sa ligne affiche « Indisponible : mar. 9 h–12 h » et le Toast « Sophie M. : indisponibilités enregistrées. ».
- Given des cellules modifiées, when je ferme le `Sheet` (`Échap` ou ✕), then l'`AlertDialog` demande confirmation ; « Continuer la saisie » garde la grille telle quelle.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
