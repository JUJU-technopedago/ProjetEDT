---
title: 'Story 2.5 : Saisir les indisponibilités récurrentes sur une grille'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_commit: 'd0e22c2f1bb68dc5ddf3f17b27fab463bfa14c59'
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
- **Tablette et souris (décision de Julien, revue) :** le glisser en zone marche de la même façon à la souris, au doigt et au stylet ; un appui bref n'agit que sur une cellule, et glisser dans la grille ne fait pas défiler le panneau.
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
- [x] `server/src/edt/domain/` : `unavailability.py` (constante de pas, validation, fusion, tri), code `INDISPONIBILITE_INVALIDE` ; `i18n/fr.json`.
- [x] `server/src/edt/adapters/db/` : `WeeklyUnavailabilityRow`, dépôt (`replace_unavailability`, lecture groupée avec `list`), migration `0007`.
- [x] `server/src/edt/application/teachers.py`, `web/teachers.py` ; régénérer `schema.d.ts`.
- [x] `app/src/features/establishment/` : `unavailability.ts`, `UnavailabilityGrid.tsx`, `UnavailabilitySheet.tsx`, colonne et bouton dans `TeachersPanel.tsx`, mutation dans `teachers-api.ts` ; `lib/format.ts`.
- [x] Tests serveur : une ligne de la matrice par test, isolation, colonnes exactes de `weekly_unavailability`, cascade.
- [x] Tests SPA : glisser en zone (rectangle sur plusieurs jours qui coche, puis qui décoche ; aperçu ; `Échap` pendant le geste), clic seul, clavier (flèches, `Espace`, `Maj`+flèches), nom accessible des cellules, copie du lundi, tout effacer, confirmation à la fermeture, Enregistrer → résumé et Toast, hachures, archivés en lecture seule ; tests de `unavailability.ts`.

**Acceptance Criteria:**
- Given Sophie MARTIN sans indisponibilité, when j'ouvre « Indisponibilités », coche au clavier mardi 9 h–12 h et enregistre, then sa ligne affiche « Indisponible : mar. 9 h–12 h » et le Toast « Sophie M. : indisponibilités enregistrées. ».
- Given des cellules modifiées, when je ferme le `Sheet` (`Échap` ou ✕), then l'`AlertDialog` demande confirmation ; « Continuer la saisie » garde la grille telle quelle.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent.

## Implementation Notes

- **Domaine** (`domain/unavailability.py`) : `UNAVAILABILITY_STEP_MINUTES = 30`, `UnavailabilitySlot` (ordonnable), `validate_unavailability` (entiers stricts, `540.0` accepté, `bool` refusé), `merge` (tri puis fusion des plages qui se touchent ou se recouvrent, jamais entre deux jours). Refus `INDISPONIBILITE_INVALIDE` avec `params.field` (`weekday`, `start_minute`, `end_minute`), `params.index` (rang dans la saisie, à partir de 0) et `params.step_minutes` (mis en forme « 30 min » par la SPA).
- **Stockage** : `weekly_unavailability (id, establishment_id, teacher_id, weekday, start_minute, end_minute)`, sans horodatage ; `CHECK` jour 1–6, bornes 420–1320, fin > début, multiples de 30 ; `ON DELETE CASCADE` vers `teacher` et `establishment` ; index sur `teacher_id`. Migration `0007`, révision figée des tests passée à `0007`.
- **Dépôt** : `list` lit toutes les plages de l'établissement en une requête et les range par professeur ; `replace_unavailability` (verrou d'écriture, `_own`, archivé = `TeacherNotFoundError`) ne réécrit les lignes et ne touche `updated_at` que si les plages changent (même règle que `replace`). `Teacher.weekly_unavailability` est hors de `state()` : « Annuler » (2.4) ne compare ni ne rétablit les plages.
- **API** : `PUT …/teachers/{id}/unavailability` corps `{"weekly_unavailability": [{weekday, start_minute, end_minute}]}` (`StrictInt | StrictFloat | null`, le domaine juge) ; réponse `TeacherResponse`, qui porte désormais `weekly_unavailability` sur toutes les routes.
- **SPA** : `unavailability.ts` (grille `[jour][ligne]`, plages ↔ cellules, rectangle, copie du lundi, hachures, nom accessible, résumé), `UnavailabilityGrid.tsx` (`<table role="grid">`, tabindex itinérant, glisser par `pointerdown`/`pointerenter` + `pointerup`/`Échap` sur la fenêtre, `Maj`+flèches = sélection `aria-selected`, `onGestureChange` pour que `Échap` d'un geste ne ferme pas le panneau), `UnavailabilitySheet.tsx` (Sheet contrôlé ; fermeture avec modifications → `AlertDialog` ; Enregistrer → Toast simple sans « Annuler », fermeture). Colonne « Indisponibilités » dans `TeachersPanel` (résumé + bouton « Indisponibilités », nom accessible « Indisponibilités de Sophie MARTIN #1 ») et résumé seul chez les archivés. `toastRefusal` déplacé dans `teachers-api.ts`. `formatWeekday(…, 'short')` et `formatTimeRange` ajoutés à `lib/format.ts`.
- **Thème** : jetons `unavailability-cell` (`#525252`) et `unavailability-cell-border` (`#737373`) ; l'ancien jeton inutilisé `availability-cell-border` est renommé. Hachures en `repeating-linear-gradient`, doublées dans le nom accessible (« …, horaire de cours »).

## Spec Change Log

## Review Triage Log

Itération 0 (trois couches : blind, edge-case, verification-gap).

| # | Constat | Verdict | Route | Preuve |
|---|---|---|---|---|
| 1 | Sélection `Maj`+flèches gardée après sortie de la grille : `Échap` ne ferme plus le `Sheet` | medium | patch | `anchor` n'est jamais effacé au blur ; `gesture` reste vrai et `onEscapeKeyDown` annule `Échap`. |
| 2 | Glisser interrompu (`pointercancel`, perte de focus de la fenêtre) jamais terminé | low | patch | Seuls `pointerup` et `Échap` sont écoutés ; correction directe. |
| 3 | « Enregistrer » actif sans modification : PUT inutile et Toast trompeur | low | patch | Bouton désactivé seulement pendant l'envoi. |
| 4 | Aucun test SPA d'un refus à l'enregistrement | medium | patch | Pré-vérifié (verification-gap). |
| 5 | Liste de plages sans taille maximale | low | patch | `UnavailabilityRequest` sans `max_length` ; correction directe. |
| 6 | Aucun test qu'un enregistrement sans changement laisse `updated_at` | medium | patch | Pré-vérifié ; retirer la garde `current != slots` ne casse aucun test. |
| 7 | Aucun test des plages renvoyées par modification, archivage, réactivation | medium | patch | Pré-vérifié (gap de régression). |
| 8 | Ces routes renvoient `weekly_unavailability: []` | false | rejet | Le service relit via `_one` → `list`, qui charge les plages ; le dépôt seul les omet. |
| 9 | Le `Sheet` peut effacer les plages après une réponse vide en cache | false | rejet | Dépend du n° 8, réfuté. |
| 10 | Glisser au doigt ou au stylet inopérant | medium | patch | Rejeté d'abord (intention « souris »), puis Julien a décidé « tablette et souris » : `touch-action: none` et cellule courante lue au `pointermove`. |
| 11 | Validation avant la recherche du professeur : 422 au lieu de 404 | low | rejet | Même ordre que la modification d'un professeur (2.4). |
| 12 | Statuts spec et sprint divergents | false | rejet | Le sprint suit à l'étape 5. |
| 13 | Bornes de la grille écrites dans le texte i18n | low | rejet | Bornes constantes ; seul le pas deviendra réglable. |
| 14 | Pas d'index sur `establishment_id` | low | rejet | Quelques centaines de lignes par établissement. |
| 15 | Professeur archivé ailleurs pendant la saisie : le `Sheet` disparaît | low | rejet | Cas rare ; correctif = instantané et message. |
| 16 | `latest.current` en retard au relâchement | low | rejet | React vide les effets passifs avant l'événement discret suivant. |
| 17 | Fermer pendant l'envoi : enregistrement gardé, Toast perdu | low | rejet | Envoi bref ; correctif = garde supplémentaire. |
| 18 | `saved` recalculé à la relecture pendant la saisie | low | rejet | Dernier enregistrement gagnant, comme les autres tableaux. |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
